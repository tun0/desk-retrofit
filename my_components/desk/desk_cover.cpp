#include "desk_cover.h"

#include <algorithm>
#include <cmath>

#include "esphome/core/log.h"

#include "freertos/FreeRTOS.h"
#include "freertos/task.h"

namespace esphome {
namespace desk {

static const char *const TAG = "desk";

void DeskCover::setup() {
  this->relay_up_->setup();
  this->relay_down_->setup();
  this->wdt_pin_->setup();
  if (this->wdog_rb_pin_ != nullptr)
    this->wdog_rb_pin_->setup();
  this->setup_adc_();

  this->apply_relays_(Dir::NONE);
  this->set_duty_(0.0f);
  this->enter_(DeskState::IDLE);

  this->position = cover::COVER_OPEN;  // unknown until the bottom limit
  this->current_operation = cover::COVER_OPERATION_IDLE;
  this->publish_state(false);

  this->main_alive_ms_.store(millis());
#ifdef USE_OTA_STATE_LISTENER
  ota::get_global_ota_callback()->add_global_state_listener(this);
#endif
  // Core 1: ESP-IDF runs the WiFi task on core 0 at a higher priority, so
  // there a WiFi burst can delay a tick. Core 1 holds ESPHome's loop task,
  // at priority 1, which this task pre-empts.
  if (xTaskCreatePinnedToCore(&DeskCover::task_trampoline_, "desk_ctl", 4096,
                              this, configMAX_PRIORITIES - 3, &this->task_,
                              1) != pdPASS) {
    // No task, no kicks: the hardware keeps the drive off. Say so.
    ESP_LOGE(TAG, "control task not created");
    this->mark_failed();
  }
}

void DeskCover::task_trampoline_(void *arg) {
  static_cast<DeskCover *>(arg)->control_loop_();
}

void DeskCover::control_loop_() {
  this->wdog_self_test_();
  TickType_t last = xTaskGetTickCount();
  this->last_rise_ms_ = wall_ms_();
  for (;;) {
    const DeskState before = this->state_.load();
    this->tick_();

    // Kick AFTER a complete iteration, never on a timer. A hardware PWM
    // or an RTOS-driven pulse would keep kicking through a wedged loop
    // and the external monostable would protect nothing.
    //
    // A late kick may follow a watchdog trip: hardware has cut drive while
    // this state machine still holds relays and duty, and the kick would
    // restore both at once. So the check sits right before the kick, where
    // a stall anywhere in the iteration shows: fault (FET off now) and hold
    // kicks until an IDLE tick has released the relays. A tick that started
    // in IDLE or FAULT and still has relays released is safe to kick late;
    // the IDLE tick that energises a relay for a move is not, so IDLE
    // defers energising by a tick when the gap is already late.
    // Timed from the last rising edge: only those retrigger U2.
    // Check and kick in one critical section: a stall landing between them
    // (ESPHome's flash writes run on this core too and stall it)
    // would pass the check and then kick after a trip.
    // Timed by esp_timer, not millis(): that is the FreeRTOS tick count,
    // which can lag a stall it should be measuring.
    bool late = false;
    portENTER_CRITICAL(&this->kick_mux_);
    const bool released =
        (before == DeskState::IDLE || before == DeskState::FAULT) &&
        this->relays_released_.load();
    if (this->kick_hold_ && released)
      this->kick_hold_ = false;
    // A stall in IDLE or FAULT is harmless, and must not be blamed on the
    // first tick of the next move when this tick's kick is a falling edge.
    if (released)
      this->last_rise_ms_ = wall_ms_();
    if (!this->kick_hold_ && wall_ms_() - this->last_rise_ms_ > LATE_TICK_MS &&
        !released) {
      late = true;
      this->kick_hold_ = true;
    }
    if (!this->kick_hold_) {
      this->wdt_level_ = !this->wdt_level_;
      this->wdt_pin_->digital_write(this->wdt_level_);
      if (this->wdt_level_)
        this->last_rise_ms_ = wall_ms_();
    }
    portEXIT_CRITICAL(&this->kick_mux_);
    if (late)
      this->fault_("control loop late, watchdog may have tripped");

    // After a stall, carry on from now instead of running the missed ticks
    // back to back: that would shrink the current filter's ~25 ms to
    // microseconds, and one commutator dip could read as the limit switch.
    if (xTaskDelayUntil(&last, pdMS_TO_TICKS(TICK_MS)) == pdFALSE)
      last = xTaskGetTickCount();
  }
}

void DeskCover::tick_() {
  const uint32_t now = millis();
  const uint32_t in_state = now - this->state_entered_ms_;
  const float amps = this->read_current_();
  this->amps_.store(amps);
  this->read_supply_();
  // The end-stop, near-cap and decay checks use this, not single samples.
  // Filtered signed, then the magnitude taken:
  // filtering |I| would rectify noise and zero error into a floor that can
  // sit above the 0.10 A end-stop threshold. The sign is constant within a
  // move (U4 is in the motor leg).
  this->amps_filt_ += (amps - this->amps_filt_) / 5.0f;
  // A non-finite value would stick here and make every threshold compare
  // false: the stall, end-stop and decay checks would all fail open.
  if (!std::isfinite(this->amps_filt_))
    this->amps_filt_ = std::isfinite(amps) ? amps : 0.0f;
  const float filt = std::fabs(this->amps_filt_);

  const DeskState state = this->state_.load();
  const bool driving = state == DeskState::RAMPING ||
                       state == DeskState::RUNNING ||
                       state == DeskState::STOPPING;

  // Duty-cycle bucket: fills with drive time, drains at 1/REST_PER_RUN.
  if (driving) {
    this->run_ms_ += TICK_MS;
  } else if (this->run_ms_ > 0.0f) {
    this->run_ms_ -= static_cast<float>(TICK_MS) / REST_PER_RUN;
    if (this->run_ms_ < 0.0f)
      this->run_ms_ = 0.0f;
  }

  if (this->shutdown_.load() && state != DeskState::IDLE &&
      state != DeskState::FAULT && state != DeskState::DECAYING) {
    this->fault_("shutting down");
    return;
  }
  // Failed reads return the last value: a run of them would leave the cap
  // and the stall and limit rules looking at a frozen current.
  if (this->adc_read_fails_ >= ADC_FAIL_TICKS && !this->fault_latched_) {
    this->fault_("current sensor read failed");
    return;
  }
  if (this->vsw_read_fails_ >= ADC_FAIL_TICKS && !this->fault_latched_) {
    this->fault_("supply sensor read failed");
    return;
  }
  // VSW collapsing while driving is the supply folding back or tripping
  // (README §7.2): a stall the current cap did not stop (a supply giving up
  // below the cap, or U4 failed). Caught here if it falls slowly enough;
  // a hard trip browns the board out, which stops the desk anyway.
  if (driving && this->vsw_.load() < this->supply_fault_v_) {
    if (++this->vsw_low_ticks_ >= SUPPLY_LOW_TICKS) {
      this->fault_("stall: supply collapsed");
      return;
    }
  } else {
    this->vsw_low_ticks_ = 0;
  }
  // Rocker release reaches us through ESPHome's main loop. If that has
  // stalled (a blocking API call), stop rather than run on.
  if ((state == DeskState::RAMPING || state == DeskState::RUNNING) &&
      // Signed: loop() may have stored a time newer than this tick's now.
      static_cast<int32_t>(now - this->main_alive_ms_.load()) >
          static_cast<int32_t>(MAIN_STALL_MS) &&
      this->request_.load() != 0) {
    ESP_LOGW(TAG, "main loop stalled, stopping");
    this->request_.store(0);
  }
  if (this->ota_.load() && this->request_.load() != 0)
    this->request_.store(0);

  const int8_t req = this->request_.load();

  switch (state) {
    case DeskState::IDLE: {
      // The only place relays are written. Releasing here, every tick, is
      // what returns them to brake after DECAYING; it is idempotent.
      this->apply_relays_(Dir::NONE);
      this->relays_released_.store(true);

      // Track the ratiometric zero (~0.3 s time constant), once current is
      // known to be 0: U4 sits in the brake loop, so a coasting motor's
      // brake current flows through it for a while after the release.
      // The zero moves with the 5 V rail (+/-125 mV), U4's own offset, the
      // R1/R2 ratio and the ADC (README §7.2); past ZERO_RANGE_MV the
      // sensor (or its supply) is broken, and a zero that far off could
      // mask a stall, so fault rather than follow it.
      if (in_state >= ZERO_SETTLE_MS)
        this->zero_mv_ += (this->last_sensor_mv_ - this->zero_mv_) / 64.0f;
      if (!this->fault_latched_ && std::fabs(this->zero_mv_ - 2500.0f) > ZERO_RANGE_MV) {
        this->zero_mv_ = 2500.0f;
        this->fault_("current sensor zero out of range");
        break;
      }

      if (this->fault_latched_) {
        this->enter_(DeskState::FAULT);
        break;
      }
      if (req != 0 && (this->shutdown_.load() || this->ota_.load())) {
        this->request_.store(0);
        break;
      }
      // WDOG stuck high: a hang would no longer cut the drive.
      if (req != 0 && this->wdog_failed_.load()) {
        ESP_LOGE(TAG, "watchdog self-test failed (%s): move refused",
                 this->wdog_result_.load());
        this->request_.store(0);
        break;
      }
      if (req != 0 && this->handset_fault_.load()) {
        ESP_LOGE(TAG, "handset supply reversed: move refused until rewired and rebooted");
        this->request_.store(0);
        break;
      }
      if (req != 0 && this->fet_failed_.load()) {
        ESP_LOGE(TAG, "current flowed with the FET off: move refused until reboot");
        this->request_.store(0);
        break;
      }
      if (this->fault_cleared_ && now - this->fault_cleared_ms_ >= CLEAR_LOCKOUT_MS)
        this->fault_cleared_ = false;
      if (req != 0 && this->fault_cleared_) {
        ESP_LOGW(TAG, "fault just cleared: move ignored, press again");
        this->request_.store(0);
        break;
      }
      if (req != 0 && this->dead_end_up_ && this->dead_end_down_) {
        ESP_LOGE(TAG, "no current either way: check the motor wiring and "
                      "current sensor, then reboot");
        this->request_.store(0);
        break;
      }
      if (req != 0 && (req > 0 ? this->dead_end_up_ : this->dead_end_down_)) {
        ESP_LOGW(TAG, "last move %s saw no current: refused until one %s does",
                 req > 0 ? "up" : "down", req > 0 ? "down" : "up");
        this->request_.store(0);
        break;
      }
      // Without current sensing the ramp has no cap (README §7.2).
      if (req != 0 && !this->adc_ok_.load()) {
        ESP_LOGE(TAG, "current sensing unavailable: move refused");
        this->request_.store(0);
        break;
      }
      // No motor supply (USB alone on the bench, or VSENSE broken): a move
      // would ramp to full with no current and read that as a limit switch.
      if (req != 0 && !(this->vsw_.load() >= this->supply_fault_v_)) {
        ESP_LOGE(TAG, "supply at %.1f V: move refused", this->vsw_.load());
        this->request_.store(0);
        break;
      }
      // Start only with room in the duty-cycle budget for a whole move, so
      // an accepted move is never cut short by it.
      if (req != 0 && this->run_ms_ + this->max_run_ms_ > RUN_BUDGET_MS) {
        ESP_LOGW(TAG, "duty-cycle limit: resting for %u s",
                 static_cast<unsigned>((this->run_ms_ + this->max_run_ms_ -
                                        RUN_BUDGET_MS) * REST_PER_RUN / 1000));
        this->request_.store(0);
        break;
      }
      // The relays released this IDLE's first tick: let the armatures land
      // and the brake current fall before a contact moves again. Time alone
      // is not enough: a coasting motor's brake current runs through U4, and
      // energising a relay opens its NC contact on it (invariant 2).
      if (req != 0 && (in_state < this->settle_ms_ + TICK_MS ||
                       filt > DECAYED_A))
        break;
      // A stall since the last kick would make this tick's kick late, and
      // the late-tick rule then faults a move that never drove. Defer: this
      // tick's kick, relays still released, restarts the clock.
      if (req != 0 && wall_ms_() - this->last_rise_ms_ > LATE_TICK_MS)
        break;
      if (req != 0) {
        this->dir_ = req > 0 ? Dir::UP : Dir::DOWN;
        this->idle_zero_mv_ = this->zero_mv_;
        this->settle_mv_sum_ = 0.0f;
        this->settle_mv_n_ = 0;
        this->run_a_ = 0.0f;
        this->set_duty_(0.0f);
        this->ramp_duty_ = 0.0f;
        this->ramp_peak_ = 0.0f;
        this->ramp_peak_ms_ = now;
        this->relays_released_.store(false);
        this->apply_relays_(this->dir_);
        this->move_started_ms_ = now;
        this->capped_ticks_ = 0;
        this->move_peak_a_ = 0.0f;
        this->cut_from_duty_ = 0.0f;
        this->fet_suspect_ = false;
        this->at_bottom_.store(false);
        this->enter_(DeskState::SETTLING);
      }
      break;
    }

    case DeskState::SETTLING: {
      // Contacts have moved; give them time to stop bouncing before any
      // current flows through them. With the FET off none can: current
      // here means something bypasses Q5, and the motor already runs, so
      // check every tick rather than once at the end.
      if (filt > FET_OFF_MAX_A) {
        if (filt > FET_FAILED_A)
          this->fet_failed_.store(true);
        this->fet_suspect_ = true;
        this->fault_("current with the FET off");
        break;
      }
      // Second half: contacts have landed. The zero has moved with the
      // relay's stray field on U4 and its coil's load on the 5 V rail, by
      // as much as the 0.10 A end-stop threshold; re-measure it for this
      // move. The check above bounds the shift to under FET_OFF_MAX_A.
      if (2 * in_state >= this->settle_ms_) {
        this->settle_mv_sum_ += this->last_sensor_mv_;
        this->settle_mv_n_++;
      }
      if (in_state >= this->settle_ms_) {
        if (this->settle_mv_n_ > 0) {
          this->zero_mv_ = this->settle_mv_sum_ / this->settle_mv_n_;
          this->amps_filt_ = 0.0f;
        }
        this->enter_(DeskState::RAMPING);
      }
      break;
    }

    case DeskState::RAMPING: {
      if (req == 0 || req != static_cast<int8_t>(this->dir_.load())) {
        // A tap that got this far with no current is a dead sensor (or a
        // motor not connected): the limit path below never sees a tap.
        if (this->ramp_duty_ >= TAP_DEAD_DUTY && this->move_peak_a_ < SAW_CURRENT_A)
          this->mark_dead_end_();
        this->enter_(DeskState::STOPPING);
        break;
      }
      if (this->near_cap_(filt)) {
        this->fault_("stall: too long at the current cap");
        break;
      }
      // The PWM stage acts as a buck: a blocked motor draws ~11.6 A x duty
      // from a supply that holds 29 V (README §2.4). Unfiltered, so the cap
      // reacts within a tick (cap_duty_).
      if (std::fabs(amps) >= this->stall_a_())
        this->cap_duty_(std::fabs(amps));
      else
        this->ramp_duty_ += static_cast<float>(TICK_MS) / this->ramp_up_ms_;
      this->set_duty_(this->ramp_duty_ >= 1.0f ? 1.0f : this->ramp_duty_);
      if (this->ramp_duty_ >= 1.0f) {
        this->ramp_duty_ = 1.0f;  // near_cap_ compares it with cut_from_duty_
        this->enter_(DeskState::RUNNING);
        break;
      }
      // A ramp that stops gaining is an obstruction, held at the cap: a
      // backstop to near_cap_, given its own length on top of the stall
      // time.
      if (this->ramp_duty_ > this->ramp_peak_) {
        this->ramp_peak_ = this->ramp_duty_;
        this->ramp_peak_ms_ = now;
      } else if (now - this->ramp_peak_ms_ >=
                 this->stall_ms_ + this->ramp_up_ms_) {
        this->fault_("stall: held at the current cap");
        break;
      }
      if (now - this->move_started_ms_ > this->max_run_ms_)
        this->fault_("travel timeout");
      break;
    }

    case DeskState::RUNNING: {
      if (req == 0 || req != static_cast<int8_t>(this->dir_.load())) {
        this->enter_(DeskState::STOPPING);
        break;
      }
      // Running current, for near_cap_: slower than filt, so the rise of a
      // stall overshoot moves it little before the cap trips.
      this->run_a_ += (std::fabs(amps) - this->run_a_) / 20.0f;
      // Current collapsing to zero means a limit switch opened. That is a
      // normal, repeatable mechanical reference, not a fault. U4 sits in the
      // motor leg, so its sign follows direction: compare magnitudes.
      // Filtered (~25 ms), so one low sample or a commutator-ripple dip
      // cannot end a move partway and report the bottom.
      if (this->near_cap_(filt)) {
        this->fault_("stall: too long at the current cap");
        break;
      }
      if (filt < 0.10f) {
        ESP_LOGI(TAG, "limit reached (current collapsed)");
        // Never saw current: an end stop, or a dead sensor. Either way, not
        // again this way until a move the other way has seen current.
        if (this->move_peak_a_ < SAW_CURRENT_A)
          this->mark_dead_end_();
        this->at_bottom_.store(this->dir_ == Dir::DOWN);
        this->request_.store(0);
        this->enter_(DeskState::STOPPING);
        break;
      }
      // The supply holds its voltage well past the motor's running current
      // (README §2.4), so a stall at full duty is an overshoot toward
      // ~11.6 A, not current pinned at a supply limit. At the cap, back to
      // RAMPING: it holds current there, and faults if the duty stops
      // gaining. Interim rule until the README §8.2 traces allow the dI/dt
      // detector of APPENDIX §1.1.
      if (std::fabs(amps) >= this->stall_a_()) {
        this->cap_duty_(std::fabs(amps));
        this->set_duty_(this->ramp_duty_);
        this->ramp_peak_ = this->ramp_duty_;
        this->ramp_peak_ms_ = now;
        this->enter_(DeskState::RAMPING);
        break;
      }
      if (now - this->move_started_ms_ > this->max_run_ms_) {
        this->fault_("travel timeout");
        break;
      }
      break;
    }

    case DeskState::STOPPING: {
      // Fall from the current duty at the full-scale slope (100% per
      // ramp_down_ms_), so a short tap never steps up first. At the stall
      // threshold the FET goes off at once: a blocked desk needs no soft
      // stop.
      float f = this->duty_ - static_cast<float>(TICK_MS) / this->ramp_down_ms_;
      if (std::fabs(amps) >= this->stall_a_())
        f = 0.0f;
      this->set_duty_(f <= 0.0f ? 0.0f : f);
      if (f <= 0.0f)
        this->enter_(DeskState::DECAYING);
      break;
    }

    case DeskState::DECAYING: {
      // FET is off; relays stay put until current has decayed. IDLE then
      // releases them.
      this->set_duty_(0.0f);
      // SETTLING faults on the first tick over FET_OFF_MAX_A; a bypass that
      // crossed it mid-sample shows its full current here.
      if (this->fet_suspect_ && filt > FET_FAILED_A)
        this->fet_failed_.store(true);
      if (in_state >= this->settle_ms_) {
        this->dir_ = Dir::NONE;
        this->zero_mv_ = this->idle_zero_mv_;
        this->enter_(DeskState::IDLE);
      }
      break;
    }

    case DeskState::FAULT: {
      this->set_duty_(0.0f);
      // Consume the flag every tick, so a stop sent during the hold period
      // is discarded rather than acted on later.
      if (this->clear_fault_.exchange(false) && in_state >= FAULT_HOLD_MS) {
        ESP_LOGI(TAG, "fault cleared (%s)", this->fault_reason_);
        // Re-measure rather than trust a zero IDLE may have just rejected:
        // a move in IDLE's first 500 ms would otherwise run on it.
        this->seed_zero_();
        this->fault_latched_ = false;
        this->fault_reason_ = nullptr;
        this->fault_cleared_ms_ = now;
        this->fault_cleared_ = true;
        this->enter_(DeskState::IDLE);
      }
      break;
    }
  }
}

// Cut duty at the cap (desk_cover.h CAP_BACKOFF): by the cap / amps, and
// to no more than the duty at which a blocked motor draws the cap.
void DeskCover::cap_duty_(float amps) {
  const float cap = this->stall_a_();
  // A cut while still recovering from the last keeps the original target.
  if (this->ramp_duty_ >= this->cut_from_duty_)
    this->cut_from_duty_ = this->ramp_duty_;
  this->ramp_duty_ = std::min(this->ramp_duty_ * std::min(CAP_BACKOFF, cap / amps),
                              cap * WINDING_OHMS / SUPPLY_V);
}

// Tracks the move's peak current, and true once it has spent stall_ms_ in
// all held by the cap (filtered): near it (NEAR_CAP), or climbing back from
// a cut with current still above RECOVER_CAP of it. Not just ticks at the
// cap: after each cut the duty climbs back for several ticks before the
// next, and a winding warmer than the cut assumes (WINDING_OHMS) draws well
// under the cap meanwhile. A motor that was moving returns to its running
// current after a cut, and raising runs above RECOVER_CAP: recovering ticks
// count only above RUN_OVER x that too, so a passing peak costs a tick or
// two, not the whole climb back (~57 ticks from 0.43).
// Per move, not per spell: RUNNING hands back to RAMPING, which resets its
// gain timer, so an obstruction that keeps giving way could otherwise cycle
// until the travel timeout.
bool DeskCover::near_cap_(float filt) {
  if (filt > this->move_peak_a_) {
    this->move_peak_a_ = filt;
    if (filt >= SAW_CURRENT_A)
      this->dead_end_up_ = this->dead_end_down_ = false;
  }
  const float cap = this->stall_a_();
  const bool recovering = this->ramp_duty_ < this->cut_from_duty_;
  if (!recovering)
    this->cut_from_duty_ = 0.0f;
  const float recover_a = std::max(RECOVER_CAP * cap, RUN_OVER * this->run_a_);
  if (filt < NEAR_CAP * cap && !(recovering && filt >= recover_a))
    return false;
  return ++this->capped_ticks_ * TICK_MS >= this->stall_ms_;
}

void DeskCover::mark_dead_end_() {
  (this->dir_ == Dir::UP ? this->dead_end_up_ : this->dead_end_down_) = true;
  ESP_LOGW(TAG, "no current seen this move");
}

void DeskCover::apply_relays_(Dir d) {
  if (this->state_.load() != DeskState::IDLE) {
    ESP_LOGE(TAG, "relay write outside IDLE refused (state %u)",
             static_cast<unsigned>(this->state_.load()));
    return;
  }
  this->relay_up_->digital_write(d == Dir::UP);
  this->relay_down_->digital_write(d == Dir::DOWN);
}

void DeskCover::set_duty_(float duty) {
  this->duty_ = duty;
  if (this->pwm_ != nullptr)
    this->pwm_->set_level(duty);
}

void DeskCover::setup_adc_() {
  // adc_channel_ actually holds a GPIO number (see cover.py's current_pin
  // schema) - resolve it to an ADC1 channel here rather than in every
  // read_current_() call. ESP32-S3 ADC1: channels 0-9 map to GPIO1-10, in
  // order - this table does not carry over to the classic ESP32 or other
  // targets, since ADC channel-to-GPIO mapping is chip-specific.
  if (this->adc_channel_ < 1 || this->adc_channel_ > 10) {
    ESP_LOGE(TAG, "current_pin %u is not a valid ADC1 GPIO on the S3 (1-10)",
              this->adc_channel_);
    return;
  }
  const uint8_t ch_index = this->adc_channel_ - 1;

#if ESP_IDF_VERSION >= ESP_IDF_VERSION_VAL(5, 0, 0)
  this->adc_ch_ = static_cast<adc_channel_t>(ch_index);

  adc_oneshot_unit_init_cfg_t unit_cfg = {};
  unit_cfg.unit_id = ADC_UNIT_1;
  if (adc_oneshot_new_unit(&unit_cfg, &this->adc_unit_) != ESP_OK) {
    ESP_LOGE(TAG, "adc_oneshot_new_unit failed");
    return;
  }

  adc_oneshot_chan_cfg_t chan_cfg = {};
  chan_cfg.bitwidth = ADC_BITWIDTH_DEFAULT;
  chan_cfg.atten = ADC_ATTEN_DB_12;  // ~0-2.9V usable (S3 datasheet)
  if (adc_oneshot_config_channel(this->adc_unit_, this->adc_ch_, &chan_cfg) != ESP_OK) {
    ESP_LOGE(TAG, "adc_oneshot_config_channel failed");
    return;
  }
  this->adc_ok_.store(true);

  adc_cali_curve_fitting_config_t cali_cfg = {};
  cali_cfg.unit_id = ADC_UNIT_1;
  cali_cfg.chan = this->adc_ch_;
  cali_cfg.atten = ADC_ATTEN_DB_12;
  cali_cfg.bitwidth = ADC_BITWIDTH_DEFAULT;
  this->adc_calibrated_ =
      adc_cali_create_scheme_curve_fitting(&cali_cfg, &this->adc_cali_) ==
      ESP_OK;
#else
  this->adc_ch_ = static_cast<adc1_channel_t>(ch_index);
  this->adc_ok_.store(true);
  adc1_config_width(ADC_WIDTH_BIT_12);
  adc1_config_channel_atten(this->adc_ch_, ADC_ATTEN_DB_11);
  esp_adc_cal_characterize(ADC_UNIT_1, ADC_ATTEN_DB_11, ADC_WIDTH_BIT_12,
                           1100, &this->adc_cal_);
  this->adc_calibrated_ = true;
#endif

  // VSENSE on the same unit and attenuation: 29 V / 11 = 2.6 V at the pin.
  if (this->vsw_gpio_ >= 1 && this->vsw_gpio_ <= 10 &&
      this->vsw_gpio_ != this->adc_channel_) {
#if ESP_IDF_VERSION >= ESP_IDF_VERSION_VAL(5, 0, 0)
    this->vsw_ch_ = static_cast<adc_channel_t>(this->vsw_gpio_ - 1);
    if (adc_oneshot_config_channel(this->adc_unit_, this->vsw_ch_, &chan_cfg) == ESP_OK) {
      this->vsw_ok_ = true;
      adc_cali_curve_fitting_config_t vsw_cali_cfg = cali_cfg;
      vsw_cali_cfg.chan = this->vsw_ch_;
      this->vsw_calibrated_ = adc_cali_create_scheme_curve_fitting(
                                  &vsw_cali_cfg, &this->vsw_cali_) == ESP_OK;
    }
#else
    this->vsw_ch_ = static_cast<adc1_channel_t>(this->vsw_gpio_ - 1);
    adc1_config_channel_atten(this->vsw_ch_, ADC_ATTEN_DB_11);
    this->vsw_ok_ = true;
    this->vsw_calibrated_ = true;
#endif
  }
  if (!this->vsw_ok_)
    ESP_LOGE(TAG, "supply sensing unavailable: moves will be refused");

  if (!this->adc_calibrated_)
    ESP_LOGW(TAG, "ADC calibration unavailable - falling back to an "
                  "uncalibrated raw-count estimate");

  // Seed the zero now, with the drive off since reset: IDLE's slow tracking
  // takes seconds to pull 2500 mV onto a +/-125 mV offset, and a move in
  // that time would read the offset as up to ~0.7 A of motor current.
  this->seed_zero_();
}

// Only with the drive off (setup, or a fault clear long after DECAYING).
void DeskCover::seed_zero_() {
  // 8 calls of ADC_AVG reads each: 64 samples, as many as one tick's
  // budget comfortably allows.
  float sum = 0.0f;
  for (int i = 0; i < 8; i++) {
    this->read_current_();
    sum += this->last_sensor_mv_;
  }
  this->zero_mv_ = sum / 8.0f;
}

// Pin millivolts on the current (vsw false) or supply channel. Averaged: one
// S3 ADC sample is a few mV noisy (1 mV at ISENSE is ~15 mA), and single
// samples drive the ramp cap and the end-stop filter.
bool DeskCover::read_mv_(bool vsw, int &mv) {
  int sum = 0;
  for (int i = 0; i < ADC_AVG; i++) {
    int one = 0;
#if ESP_IDF_VERSION >= ESP_IDF_VERSION_VAL(5, 0, 0)
    if (this->adc_unit_ == nullptr ||
        adc_oneshot_read(this->adc_unit_, vsw ? this->vsw_ch_ : this->adc_ch_,
                         &one) != ESP_OK)
      return false;
#else
    one = adc1_get_raw(vsw ? this->vsw_ch_ : this->adc_ch_);
#endif
    sum += one;
  }
  const int raw = (sum + ADC_AVG / 2) / ADC_AVG;

  if (vsw ? this->vsw_calibrated_ : this->adc_calibrated_) {
#if ESP_IDF_VERSION >= ESP_IDF_VERSION_VAL(5, 0, 0)
    return adc_cali_raw_to_voltage(vsw ? this->vsw_cali_ : this->adc_cali_,
                                   raw, &mv) == ESP_OK;
#else
    mv = static_cast<int>(esp_adc_cal_raw_to_voltage(raw, &this->adc_cal_));
    return true;
#endif
  }
  // Uncalibrated fallback: 12-bit reading taken as a 3.3V span (the S3's
  // real span at 12 dB is nearer 3.1V, so this reads a few % high).
  // Less accurate than the calibrated path, but keeps the loop running
  // rather than faulting on a chip without eFuse calibration data.
  mv = static_cast<int>(raw * 3300.0f / 4095.0f);
  return true;
}

void DeskCover::read_supply_() {
  if (!this->vsw_ok_)
    return;  // vsw_ stays NaN: every move is refused
  int mv = 0;
  if (!this->read_mv_(true, mv)) {
    if (this->vsw_read_fails_ < 255) this->vsw_read_fails_++;
    return;
  }
  this->vsw_read_fails_ = 0;
  this->vsw_.store(mv * (100.0f + 10.0f) / 10.0f / 1000.0f);  // R22/R23
}

float DeskCover::read_current_() {
  int mv = 0;
  if (!this->read_mv_(false, mv)) {
    if (this->adc_read_fails_ < 255) this->adc_read_fails_++;
    return this->amps_.load();
  }
  this->adc_read_fails_ = 0;

  // Undo the R1(10k)/R2(20k) divider, then the ACS712ELCTR-20A-T's zero
  // offset and 100mV/A sensitivity (Allegro's datasheet figure at 5.0V, see
  // README §4.4). Both are ratiometric to VCC: the offset is VCC/2, measured
  // in IDLE rather than assumed (zero_mv_), so the sensitivity scales with
  // it too. Signed by direction (the sensor is in the motor leg); which
  // direction reads negative is not yet measured. Only magnitudes are used.
  const float sensor_mv = mv * (10.0f + 20.0f) / 20.0f;
  this->last_sensor_mv_ = sensor_mv;
  // The scale uses the zero clamped to its valid window: a dead sensor seeds
  // a zero of ~0 before IDLE's range check faults it, and dividing by that
  // would yield NaN.
  const float vcc_zero = std::min(std::max(this->zero_mv_, 2500.0f - ZERO_RANGE_MV),
                                  2500.0f + ZERO_RANGE_MV);
  return (sensor_mv - this->zero_mv_) / (SENS_MV_PER_A * vcc_zero / 2500.0f);
}

// Boot self-test of the hardware watchdog through its readback: WDOG low
// with no kick, high once kicked, low again after the kicks stop. Catches
// what holds WDOG high for good (R7 open, C1 or D10 shorted or leaky,
// README §6.5), which nothing else notices until the hang it should have
// caught. Runs before the first tick, relays released and FET off since
// setup(), so the watchdog cutting drive here changes nothing.
void DeskCover::wdog_self_test_() {
  if (this->wdog_rb_pin_ == nullptr) {
    this->wdog_result_.store("off (no readback pin)");
    return;
  }
  const char *fail = nullptr;
  // No kick yet this boot. A power-up edge may have triggered U2: allow it
  // one timeout to fall.
  if (this->wait_wdog_low_(wall_ms_()) < 0) {
    fail = "WDOG high with no kick";
  } else {
    // Two rising edges, ending low as the loop expects.
    for (int i = 0; i < 4; i++) {
      this->wdt_level_ = !this->wdt_level_;
      this->wdt_pin_->digital_write(this->wdt_level_);
      if (this->wdt_level_)
        this->last_rise_ms_ = wall_ms_();
      vTaskDelay(pdMS_TO_TICKS(TICK_MS));
    }
    if (!this->wdog_rb_pin_->digital_read()) {
      fail = "WDOG stayed low while kicked";
    } else {
      const int32_t ms = this->wait_wdog_low_(this->last_rise_ms_);
      if (ms < 0)
        fail = "WDOG stuck high after the kicks stopped";
      else
        this->wdog_timeout_ms_.store(static_cast<uint32_t>(ms));
    }
  }
  if (fail != nullptr) {
    this->wdog_result_.store(fail);
    this->wdog_failed_.store(true);
    ESP_LOGE(TAG, "watchdog self-test failed: %s; moves refused", fail);
    return;
  }
  this->wdog_result_.store("passed");
  ESP_LOGI(TAG, "watchdog self-test passed, timeout %u ms",
           static_cast<unsigned>(this->wdog_timeout_ms_.load()));
  if (this->wdog_timeout_ms_.load() < WDOG_MIN_TIMEOUT_MS)
    ESP_LOGW(TAG, "watchdog timeout under %u ms",
             static_cast<unsigned>(WDOG_MIN_TIMEOUT_MS));
}

// Milliseconds from from_ms until the readback reads low, or -1 if it is
// still high WDOG_LOW_WITHIN_MS after from_ms.
int32_t DeskCover::wait_wdog_low_(uint32_t from_ms) {
  for (;;) {
    const uint32_t ms = wall_ms_() - from_ms;
    if (!this->wdog_rb_pin_->digital_read())
      return static_cast<int32_t>(ms);
    if (ms >= WDOG_LOW_WITHIN_MS)
      return -1;
    vTaskDelay(1);
  }
}

void DeskCover::enter_(DeskState s) {
  this->state_.store(s);
  this->state_entered_ms_ = millis();
}

void DeskCover::fault_(const char *why) {
  // FET off now, no ramp. Relays are released by IDLE after DECAYING, which
  // then latches into FAULT - never in the same tick as the FET turning off.
  // Before the log line, which can block on a full buffer.
  this->set_duty_(0.0f);
  ESP_LOGW(TAG, "fault: %s", why);
  this->fault_reason_ = why;
  this->fault_latched_ = true;
  this->request_.store(0);
  this->enter_(DeskState::DECAYING);
}

// ---------------------------------------------------------------------
// ESPHome main loop: UI and Home Assistant only. No motion decisions here.
// ---------------------------------------------------------------------
void DeskCover::loop() {
  this->main_alive_ms_.store(millis());
  const float pos =
      this->at_bottom_.load() ? cover::COVER_CLOSED : cover::COVER_OPEN;
  const DeskState st = this->state_.load();

  auto op = cover::COVER_OPERATION_IDLE;
  if (st == DeskState::RAMPING || st == DeskState::RUNNING ||
      st == DeskState::STOPPING)
    op = this->dir_ == Dir::UP ? cover::COVER_OPERATION_OPENING
                               : cover::COVER_OPERATION_CLOSING;

  if (pos != this->position || op != this->current_operation) {
    this->position = pos;
    this->current_operation = op;
    this->publish_state(false);
  }
}

void DeskCover::on_shutdown() {
  // Before a reboot (OTA, API, safe or forced): stop with the FET off and
  // let DECAYING release the relays, rather than have the reset drop them
  // with current still flowing.
  this->shutdown_.store(true);
  this->wait_idle_(4 * this->settle_ms_);
}

// Done once an IDLE tick has released the relays (FAULT is only ever
// entered from such a tick).
bool DeskCover::wait_idle_(uint32_t max_ms) {
  for (uint32_t waited = 0; waited < max_ms; waited += TICK_MS) {
    if (this->relays_released_.load())
      return true;
    vTaskDelay(pdMS_TO_TICKS(TICK_MS));
  }
  return false;
}

#ifdef USE_OTA_STATE_LISTENER
void DeskCover::on_ota_global_state(ota::OTAState state, float progress,
                                    uint8_t error, ota::OTAComponent *comp) {
  // Called from the main loop before the backend erases flash. Erase and
  // write stall this task (cache off), and mid-move the hardware watchdog
  // would then cut drive with no ramp. So ramp down and release the relays
  // first, and start nothing until the OTA ends.
  if (state == ota::OTA_STARTED) {
    this->ota_.store(true);
    if (!this->wait_idle_(this->ramp_down_ms_ + 4 * this->settle_ms_))
      ESP_LOGW(TAG, "OTA started before the desk stopped");
  } else if (state == ota::OTA_ERROR || state == ota::OTA_ABORT) {
    this->ota_.store(false);
  }
}
#endif

cover::CoverTraits DeskCover::get_traits() {
  auto traits = cover::CoverTraits();
  traits.set_supports_position(false);
  traits.set_supports_stop(true);
  // Open/closed is only known at the bottom limit; keep both directions
  // available in Home Assistant regardless.
  traits.set_is_assumed_state(true);
  return traits;
}

void DeskCover::control(const cover::CoverCall &call) {
  if (call.get_stop()) {
    this->request_.store(0);
    this->clear_fault_.store(true);  // only acted on in FAULT
  }
  // Open/close arrive as position 1.0/0.0. Drive that way until stop or a
  // limit switch; there is no position to aim for in phase 1.
  if (call.get_position().has_value()) {
    const float want = *call.get_position();
    if (want == cover::COVER_OPEN)
      this->request_.store(1);
    else if (want == cover::COVER_CLOSED)
      this->request_.store(-1);
  }
}

void DeskCover::dump_config() {
  ESP_LOGCONFIG(TAG, "Desk cover:");
  ESP_LOGCONFIG(TAG, "  tick %u Hz, ramp %u/%u ms, settle %u ms",
                static_cast<unsigned>(TICK_HZ),
                static_cast<unsigned>(this->ramp_up_ms_),
                static_cast<unsigned>(this->ramp_down_ms_),
                static_cast<unsigned>(this->settle_ms_));
  ESP_LOGCONFIG(TAG, "  max run %u ms, duty-cycle budget %u s at 1:%u",
                static_cast<unsigned>(this->max_run_ms_),
                static_cast<unsigned>(RUN_BUDGET_MS / 1000),
                static_cast<unsigned>(REST_PER_RUN));
  ESP_LOGCONFIG(TAG, "  current cap %.2f A up, %.2f A down; %u ms near it per move",
                this->stall_up_a_, this->stall_down_a_,
                static_cast<unsigned>(this->stall_ms_));
  ESP_LOGCONFIG(TAG, "  supply fault below %.1f V (GPIO%u)",
                this->supply_fault_v_, static_cast<unsigned>(this->vsw_gpio_));
  LOG_PIN("  Relay up: ", this->relay_up_);
  LOG_PIN("  Relay down: ", this->relay_down_);
  LOG_PIN("  Watchdog: ", this->wdt_pin_);
  LOG_PIN("  Watchdog readback: ", this->wdog_rb_pin_);
  if (this->wdog_rb_pin_ != nullptr)
    ESP_LOGCONFIG(TAG, "  watchdog self-test: %s, timeout %u ms",
                  this->wdog_result_.load(),
                  static_cast<unsigned>(this->wdog_timeout_ms_.load()));
  // Bytes never used of the 4096 (IDF counts stack in bytes); also logged
  // again whenever a log client connects, after real moves have run.
  if (this->task_ != nullptr)
    ESP_LOGCONFIG(TAG, "  control task stack unused: %u bytes",
                  static_cast<unsigned>(uxTaskGetStackHighWaterMark(this->task_)));
}

}  // namespace desk
}  // namespace esphome
