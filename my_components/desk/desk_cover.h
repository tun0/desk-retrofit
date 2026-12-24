#pragma once

#include <atomic>
#include <cmath>

#include "esphome/core/component.h"
#include "esphome/core/hal.h"
#include "esphome/components/cover/cover.h"
#include "esphome/components/output/float_output.h"
#include "esphome/core/defines.h"
#ifdef USE_OTA_STATE_LISTENER
#include "esphome/components/ota/ota_backend.h"
#endif

#include "esp_idf_version.h"
#include "esp_timer.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#if ESP_IDF_VERSION >= ESP_IDF_VERSION_VAL(5, 0, 0)
#include "esp_adc/adc_oneshot.h"
#include "esp_adc/adc_cali.h"
#else
#include "driver/adc.h"
#include "esp_adc_cal.h"
#endif

namespace esphome {
namespace desk {

// Motion is legal only in specific states. Relay writes are permitted in
// IDLE alone (apply_relays_() refuses anywhere else): a move enters via
// SETTLING, and every exit - normal stop or fault - leaves via DECAYING, so
// relays only ever change with the FET off for settle_ms_. Making that
// structural is what stops a later refactor switching a relay under load.
enum class DeskState : uint8_t {
  IDLE,      // relays released, FET off, desk braked
  SETTLING,  // direction chosen, waiting for contacts to settle
  RAMPING,   // PWM climbing to full
  RUNNING,   // at speed
  STOPPING,  // PWM falling
  DECAYING,  // FET off, relays still held, waiting for current to decay
  FAULT,     // latched; relays already released via DECAYING -> IDLE
};

enum class Dir : int8_t { NONE = 0, UP = 1, DOWN = -1 };

class DeskCover : public cover::Cover,
#ifdef USE_OTA_STATE_LISTENER
                  public ota::OTAGlobalStateListener,
#endif
                  public Component {
 public:
  void setup() override;
  void loop() override;
  void dump_config() override;
  void on_shutdown() override;
  float get_setup_priority() const override { return setup_priority::LATE; }

  cover::CoverTraits get_traits() override;
  void control(const cover::CoverCall &call) override;
  // Ends a move without the fault clear a cover stop also carries: for
  // automations (a lost Home Assistant connection), not for the user.
  void stop_move() { this->request_.store(0); }
  // Handset supply reversed (desk.yaml's boot check): the rockers' states,
  // which the disconnect stops also rely on, mean the opposite. Refuses
  // every move, from any source, until reboot; ends one under way.
  void set_handset_fault() {
    this->handset_fault_.store(true);
    this->request_.store(0);
  }
#ifdef USE_OTA_STATE_LISTENER
  void on_ota_global_state(ota::OTAState state, float progress, uint8_t error,
                           ota::OTAComponent *comp) override;
#endif

  void set_pwm(output::FloatOutput *pwm) { this->pwm_ = pwm; }
  void set_relay_up(GPIOPin *p) { this->relay_up_ = p; }
  void set_relay_down(GPIOPin *p) { this->relay_down_ = p; }
  void set_watchdog_pin(GPIOPin *p) { this->wdt_pin_ = p; }
  void set_watchdog_readback_pin(GPIOPin *p) { this->wdog_rb_pin_ = p; }
  void set_current_channel(uint8_t ch) { this->adc_channel_ = ch; }
  void set_supply_channel(uint8_t gpio) { this->vsw_gpio_ = gpio; }
  void set_supply_fault_v(float v) { this->supply_fault_v_ = v; }
  void set_ramp_ms(uint32_t up, uint32_t down) {
    this->ramp_up_ms_ = up;
    this->ramp_down_ms_ = down;
  }
  void set_settle_ms(uint32_t ms) { this->settle_ms_ = ms; }
  void set_limits(uint32_t max_run_ms, float stall_up_a, float stall_down_a,
                  uint32_t stall_ms) {
    this->max_run_ms_ = max_run_ms;
    this->stall_up_a_ = stall_up_a;
    this->stall_down_a_ = stall_down_a;
    this->stall_ms_ = stall_ms;
  }

  // Telemetry for the YAML side (sensors, display, logging).
  float current_amps() const { return this->amps_.load(); }
  float supply_volts() const { return this->vsw_.load(); }
  uint8_t state_id() const {
    return static_cast<uint8_t>(this->state_.load());
  }

 protected:
  static void task_trampoline_(void *arg);
  TaskHandle_t task_{nullptr};
  void control_loop_();      // runs at TICK_HZ on its own core
  void tick_();              // one iteration of the state machine
  void cap_duty_(float amps);
  bool near_cap_(float filt);
  void mark_dead_end_();
  // The cap for this move's direction: lowering draws a fraction of what
  // raising does (README §2.4), so it gets its own.
  float stall_a_() const {
    return this->dir_.load() == Dir::DOWN ? this->stall_down_a_ : this->stall_up_a_;
  }
  void apply_relays_(Dir d);
  void set_duty_(float duty);
  void setup_adc_();
  void seed_zero_();
  float read_current_();
  void read_supply_();
  bool read_mv_(bool vsw, int &mv);
  void enter_(DeskState s);
  void fault_(const char *why);
  bool wait_idle_(uint32_t max_ms);
  void wdog_self_test_();
  int32_t wait_wdog_low_(uint32_t from_ms);
  static uint32_t wall_ms_() {
    return static_cast<uint32_t>(esp_timer_get_time() / 1000);
  }

  static constexpr uint32_t TICK_HZ = 200;
  static constexpr uint32_t TICK_MS = 1000 / TICK_HZ;
  static constexpr int ADC_AVG = 8;  // ADC reads averaged per current sample
  // A stop arriving sooner than this after FAULT is ignored, so letting go
  // of the rocker promptly after a fault does not clear it.
  static constexpr uint32_t FAULT_HOLD_MS = 2000;
  // A tick later than this may already have tripped the hardware watchdog
  // (~100 ms; less with a lossy C1), and the next kick would re-enable the
  // relay and the PWM in the same instant: contacts closing under load.
  // So a late tick faults first, and kicking waits for the relays to be
  // released (README §4.5).
  static constexpr uint32_t LATE_TICK_MS = 40;
  // The manual's duty cycle: 2 min continuous, 10% on average. Drive time
  // fills a bucket that drains at a ninth of real time while idle.
  static constexpr uint32_t RUN_BUDGET_MS = 120000;
  static constexpr uint32_t REST_PER_RUN = 9;
  // ESPHome's main loop turns rocker release into a stop. If it stalls
  // (OTA, API) this long mid-move, the control task stops the desk itself.
  static constexpr uint32_t MAIN_STALL_MS = 500;
  // How long after the relays release before IDLE trusts current to be 0
  // (zero tracking): a coasting motor's brake current runs through U4.
  static constexpr uint32_t ZERO_SETTLE_MS = 500;
  // Zero tolerance budget, sensor-side (README §7.2): rail +/-125 mV, U4
  // offset ~+/-40, a 5% R1/R2 ratio ~+/-83, ADC +/-50 at the pin = +/-75:
  // ~323 mV.
  static constexpr float ZERO_RANGE_MV = 350.0f;
  // Consecutive ticks with VSW under supply_fault_v_ before a driving
  // state faults: debounces one noisy sample, still well inside the ~1 ms
  // it takes a hard stall to drain C4.
  static constexpr uint8_t SUPPLY_LOW_TICKS = 2;
  // Brake current below this counts as decayed before a relay may close.
  static constexpr float DECAYED_A = 0.3f;
  // Consecutive failed ADC reads (5 ms each) before faulting.
  static constexpr uint8_t ADC_FAIL_TICKS = 3;
  // At the cap the duty is cut by cap / amps (at least 10% per tick), and
  // to no more than BLOCKED duty, cap x winding / supply (~0.43 at 5 A,
  // ~0.17 at 2 A): there a blocked motor cannot exceed the cap whatever the supply
  // does. Proportional alone would do on a supply that holds its voltage;
  // one that limits would make lower duty mean MORE motor current.
  static constexpr float CAP_BACKOFF = 0.9f;
  static constexpr float WINDING_OHMS = 2.5f;
  // U4, ACS712ELCTR-20A-T: Allegro's typical at VCC 5 V (96-104).
  static constexpr float SENS_MV_PER_A = 100.0f;
  static constexpr float SUPPLY_V = 29.0f;
  // Current this high at the end of SETTLING, with the FET still off, means
  // something bypasses it (an MRET-to-GND bridge): the motor already runs.
  static constexpr float FET_OFF_MAX_A = 0.3f;
  // Past this it is a bypass for certain (a motor started at full voltage
  // heads for ~11.6 A), not a relay's stray field on U4 or the last of a
  // coasting motor's current: the fault then lasts until reboot.
  static constexpr float FET_FAILED_A = 1.0f;
  // Filtered current at or above this fraction of the cap counts toward
  // the stall_ms budget. A blocked motor at the cap swings ~0.9-1.0 of it
  // as the duty is cut and climbs back; a move running freely sits below.
  static constexpr float NEAR_CAP = 0.9f;
  // While the duty climbs back from a cut, current at or above this fraction
  // of the cap also counts: a blocked motor (~cap x 2.5 ohm / R, R up to ~4
  // ohm warm). Raising runs at 60-70% of the cap, so a moving motor that
  // took one peak returns to its load current above this; it counts only
  // above RUN_OVER x the move's running current too (run_a_).
  static constexpr float RECOVER_CAP = 0.5f;
  // Raising current varies 3-3.5 A (README §2.4) about run_a_'s average.
  static constexpr float RUN_OVER = 1.25f;
  // A move that never saw this much (filtered) current ran into nothing:
  // an end stop, or a sensor that reads 0 A whatever flows. Above
  // DECAYED_A/FET_OFF_MAX_A, so a residual reading cannot pass for a move,
  // and 0.15 A under lowering's 0.5-0.7 A.
  static constexpr float SAW_CURRENT_A = 0.35f;
  // A tap released at this duty or more with no current marks a dead end
  // too: any connected motor draws current by then (reasoned).
  static constexpr float TAP_DEAD_DUTY = 0.5f;
  // Requests are dropped this long after a fault clears, so a rocker
  // contact that flickers open (the clearing stop) and shut (a new move)
  // cannot drive back into what caused the fault.
  static constexpr uint32_t CLEAR_LOCKOUT_MS = 500;
  // Boot self-test: WDOG must fall this long after the last rising kick at
  // the latest. Nominal timeout ~100 ms (R7/C1); past this it never will.
  static constexpr uint32_t WDOG_LOW_WITHIN_MS = 200;
  // Shorter than this, the late-tick rule's margin is gone (TODO.md bench
  // step 2): only warned about, a short timeout errs on the safe side.
  static constexpr uint32_t WDOG_MIN_TIMEOUT_MS = 60;

  output::FloatOutput *pwm_{nullptr};
  GPIOPin *relay_up_{nullptr};
  GPIOPin *relay_down_{nullptr};
  GPIOPin *wdt_pin_{nullptr};
  GPIOPin *wdog_rb_pin_{nullptr};  // WDOG x 2/3 (R27/R28, DNP); optional
  uint8_t adc_channel_{0};  // GPIO number (see cover.py); resolved to an
                            // ADC1 channel enum in setup_adc_(), not itself
                            // a channel index
#if ESP_IDF_VERSION >= ESP_IDF_VERSION_VAL(5, 0, 0)
  adc_oneshot_unit_handle_t adc_unit_{nullptr};
  adc_cali_handle_t adc_cali_{nullptr};
  adc_channel_t adc_ch_{ADC_CHANNEL_0};
#else
  esp_adc_cal_characteristics_t adc_cal_{};
  adc1_channel_t adc_ch_{ADC1_CHANNEL_0};
#endif
  bool adc_calibrated_{false};
  // VSENSE: VSW / 11 (R22/R23) on a second ADC1 channel.
  uint8_t vsw_gpio_{0};
  float supply_fault_v_{20.0f};
#if ESP_IDF_VERSION >= ESP_IDF_VERSION_VAL(5, 0, 0)
  adc_cali_handle_t vsw_cali_{nullptr};
  adc_channel_t vsw_ch_{ADC_CHANNEL_0};
#else
  adc1_channel_t vsw_ch_{ADC1_CHANNEL_0};
#endif
  bool vsw_calibrated_{false};
  bool vsw_ok_{false};          // channel set up (setup only, then read-only)
  uint8_t vsw_read_fails_{0};   // control task only
  uint8_t vsw_low_ticks_{0};    // control task only
  std::atomic<bool> adc_ok_{false};  // unit and channel set up
  uint8_t adc_read_fails_{0};  // control task (and setup) only

  uint32_t ramp_up_ms_{500}, ramp_down_ms_{300}, settle_ms_{50};
  uint32_t max_run_ms_{35000}, stall_ms_{300};
  float stall_up_a_{5.0f}, stall_down_a_{2.0f};

  // Written by the control task, read by the ESPHome loop.
  std::atomic<DeskState> state_{DeskState::IDLE};
  std::atomic<float> amps_{0.0f};
  std::atomic<float> vsw_{NAN};  // supply after D8, volts
  // The only position knowledge phase 1 has: the bottom limit switch.
  // Dead reckoning was dropped as too unreliable - README §7.3.
  std::atomic<bool> at_bottom_{false};

  // Written by the ESPHome loop, read by the control task.
  std::atomic<int8_t> request_{0};        // +1 up, -1 down, 0 stop
  std::atomic<bool> clear_fault_{false};  // a stop command was received
  std::atomic<uint32_t> main_alive_ms_{0};  // loop() heartbeat
  std::atomic<bool> shutdown_{false};       // rebooting: stop, no new moves
  std::atomic<bool> ota_{false};            // OTA running: no new moves
  std::atomic<bool> relays_released_{true};  // set by an IDLE tick

  std::atomic<Dir> dir_{Dir::NONE};  // read by loop() for the HA state
  float duty_{0.0f};
  uint32_t state_entered_ms_{0};
  uint32_t move_started_ms_{0};
  float amps_filt_{0.0f};      // signed I low-passed (~25 ms); compare its magnitude
  float ramp_duty_{0.0f};       // RAMPING's duty, cut back at stall_a_
  float ramp_peak_{0.0f};       // highest ramp_duty_ this move
  uint32_t ramp_peak_ms_{0};    // when ramp_duty_ last rose above ramp_peak_
  uint32_t capped_ticks_{0};    // ticks this move spent near the cap
  float run_a_{0.0f};           // |I| in RUNNING, low-passed (~100 ms)
  float move_peak_a_{0.0f};     // highest filtered current this move
  float cut_from_duty_{0.0f};   // duty before the cap's last cut, 0 once regained
  bool fet_suspect_{false};     // this move faulted for current with the FET off
  // Set by a move that ended at a "limit" having never seen current; a new
  // move that way is refused until one the other way sees current.
  bool dead_end_up_{false}, dead_end_down_{false};
  uint32_t fault_cleared_ms_{0};
  bool fault_cleared_{false};   // fault_cleared_ms_ is valid
  // Sensor output at 0 A, in mV after undoing the divider. Nominally
  // VCC/2 = 2500, but the ACS712 is ratiometric to a +/-5% buck rail, so it
  // is re-measured continuously in IDLE, where current is known to be 0.
  float zero_mv_{2500.0f};
  // A move's zero is re-measured in SETTLING (relay on, FET off, current 0),
  // where the relay's field and coil load have shifted it; IDLE's is kept
  // here and restored when the move ends.
  float idle_zero_mv_{2500.0f};
  float settle_mv_sum_{0.0f};
  uint16_t settle_mv_n_{0};
  float last_sensor_mv_{2500.0f};
  bool wdt_level_{false};
  uint32_t last_rise_ms_{0};  // last rising KICK edge, the retriggering one
  bool kick_hold_{false};  // late tick: no kicks until relays are released
  float run_ms_{0.0f};     // duty-cycle bucket, see RUN_BUDGET_MS
  bool fault_latched_{false};
  const char *fault_reason_{nullptr};
  // Watchdog self-test, written once by the control task before its first
  // tick. A failure refuses every move until reboot.
  std::atomic<bool> wdog_failed_{false};
  // Over FET_FAILED_A with the FET off: Q5 shorted or MRET bridged to GND.
  // Refuses every move until reboot, like wdog_failed_.
  std::atomic<bool> fet_failed_{false};
  std::atomic<bool> handset_fault_{false};  // see set_handset_fault()
  std::atomic<const char *> wdog_result_{"not run"};
  std::atomic<uint32_t> wdog_timeout_ms_{0};
  portMUX_TYPE kick_mux_ = portMUX_INITIALIZER_UNLOCKED;
};

}  // namespace desk
}  // namespace esphome
