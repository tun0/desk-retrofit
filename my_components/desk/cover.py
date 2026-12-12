"""ESPHome external component: Slangerup desk drive.

Exposes the desk as a `cover`, so Home Assistant gets open/close/stop for
free (position waits for phase 2 sensing, README §7.3). All motion
control happens in a fixed-rate FreeRTOS task in desk_cover.cpp, not in ESPHome's cooperative main loop.
"""
import esphome.codegen as cg
import esphome.config_validation as cv
from esphome import pins
import esphome.final_validate as fv
from esphome.core import CORE
from esphome.components import cover, ota, output
from esphome.components.esp32 import include_builtin_idf_component
from esphome.const import (
    CONF_ID,
    CONF_INVERTED,
    CONF_MAX_POWER,
    CONF_MIN_POWER,
    CONF_MODE,
    CONF_NUMBER,
    CONF_PIN,
    CONF_POWER_SUPPLY,
    CONF_PULLDOWN,
    CONF_PULLUP,
)

AUTO_LOAD = ["cover"]

desk_ns = cg.esphome_ns.namespace("desk")
DeskCover = desk_ns.class_("DeskCover", cover.Cover, cg.Component)

CONF_PWM = "pwm"
CONF_RELAY_UP = "relay_up"
CONF_RELAY_DOWN = "relay_down"
CONF_WATCHDOG_PIN = "watchdog_pin"
CONF_WATCHDOG_READBACK_PIN = "watchdog_readback_pin"
CONF_CURRENT_PIN = "current_pin"
CONF_SUPPLY_PIN = "supply_pin"
CONF_SUPPLY_FAULT_V = "supply_fault_voltage"
CONF_RAMP_UP_MS = "ramp_up_ms"
CONF_RAMP_DOWN_MS = "ramp_down_ms"
CONF_SETTLE_MS = "settle_ms"
CONF_MAX_RUN_MS = "max_run_ms"
CONF_STALL_A = "stall_current"
CONF_STALL_A_DOWN = "stall_current_down"
CONF_STALL_MS = "stall_ms"



def _not_inverted(value):
    # The board drives these active-high: inverted relay pins would make
    # IDLE energise both coils (no brake at rest), and an inverted kick
    # pin changes nothing but invites confusion.
    if value.get(CONF_INVERTED):
        raise cv.Invalid("must not be inverted: this board drives it active-high")
    # Invariant 4: the drive lines' boot state comes from R8-R10, which
    # GPIO39's internal pull-up at reset, or GPIO40 driven in USB download
    # boot, would override (README 4.5).
    if value[CONF_NUMBER] in (39, 40):
        raise cv.Invalid("GPIO39/40 are not low at reset: unsafe for a drive line")
    return value


# Internal GPIO only: the kick is written inside a critical section, where an
# I/O-expander's bus call cannot run, and only on-chip pins have R8-R10's
# hardware-defined boot state.
OUTPUT_PIN = cv.All(pins.internal_gpio_output_pin_schema, _not_inverted)


def _adc1_pin(value):
    # A pin schema rather than a bare number, so ESPHome's pin-reuse check
    # sees it. ADC1 only (GPIO1-10 on the S3): ADC2 is unusable with WiFi on.
    conf = pins.internal_gpio_input_pin_schema(value)
    if not 1 <= conf[CONF_NUMBER] <= 10:
        raise cv.Invalid("must be an ADC1 pin, GPIO1-10 on the S3")
    if conf.get(CONF_INVERTED) or conf[CONF_MODE].get(CONF_PULLUP) or conf[
        CONF_MODE
    ].get(CONF_PULLDOWN):
        raise cv.Invalid("must not be inverted or pulled: it reads an analog voltage")
    return conf


def _readback_pin(value):
    # WDOG x 2/3 through R27/R28: a pull would shift that level.
    conf = pins.internal_gpio_input_pin_schema(value)
    if conf.get(CONF_INVERTED) or conf[CONF_MODE].get(CONF_PULLUP) or conf[
        CONF_MODE
    ].get(CONF_PULLDOWN):
        raise cv.Invalid("must not be inverted or pulled: it reads a divided WDOG")
    return conf


CONFIG_SCHEMA = (
    cover.cover_schema(DeskCover).extend(
        {
            # hardware
            cv.Required(CONF_PWM): cv.use_id(output.FloatOutput),
            cv.Required(CONF_RELAY_UP): OUTPUT_PIN,
            cv.Required(CONF_RELAY_DOWN): OUTPUT_PIN,
            cv.Required(CONF_WATCHDOG_PIN): OUTPUT_PIN,
            # Only with R27/R28 fitted (DNP): an open pin floats, and a
            # failed boot self-test refuses every move.
            cv.Optional(CONF_WATCHDOG_READBACK_PIN): _readback_pin,
            cv.Required(CONF_CURRENT_PIN): _adc1_pin,
            cv.Required(CONF_SUPPLY_PIN): _adc1_pin,
            # motion
            # Floors: a faster ramp up takes duty steps too coarse for the
            # current cap to hold (README §7.2); settle_ms is the relay
            # sequencing rule's current-decay time (README §4.5).
            # Ceilings: a ramp is a soft start, not a slow mode; C4's ripple
            # rating assumes partial duty lasts seconds at most. An
            # OTA start blocks ESPHome's loop for up to ramp_down_ms + 4x
            # settle_ms (4 s at the ceilings), against its 5 s task watchdog.
            cv.Optional(CONF_RAMP_UP_MS, default=500): cv.int_range(min=200, max=2000),
            cv.Optional(CONF_RAMP_DOWN_MS, default=300): cv.int_range(min=50, max=2000),
            cv.Optional(CONF_SETTLE_MS, default=50): cv.int_range(min=50, max=500),
            # safety
            # Full travel is ~20 s at the nominal 25 mm/s, slower under load.
            # At most the 2 min duty-cycle budget, or no move could start.
            cv.Optional(CONF_MAX_RUN_MS, default=35000): cv.int_range(min=1000, max=120000),
            # The current cap, at every duty (desk_cover.cpp cap_duty_,
            # README 7.2). Raising runs at 3-3.5 A with peaks past 4 A
            # (measured, README 2.4); a blocked motor heads for ~11.6 A.
            # Above 8 A the cap stops protecting much; 0 would cap every tick.
            cv.Optional(CONF_STALL_A, default=5.0): cv.float_range(min=0.5, max=8.0),
            # Lowering draws 0.5-0.7 A (measured): the raising cap would let
            # it push 7-10x that into an obstruction first.
            cv.Optional(CONF_STALL_A_DOWN, default=2.0): cv.float_range(min=0.5, max=8.0),
            # A move faults after stall_ms in all near the cap (90% of it,
            # filtered), or once the duty has not gained for stall_ms +
            # ramp_up_ms at the cap: C4's ripple rating allows seconds.
            cv.Optional(CONF_STALL_MS, default=300): cv.int_range(min=50, max=2000),
            # VSW below this while driving is the supply folding back
            # (README §7.2). Above U5's ~7 V dropout so the firmware
            # still runs to see it; below the ~29 V a running desk holds.
            cv.Optional(CONF_SUPPLY_FAULT_V, default=20.0): cv.float_range(min=8.0, max=26.0),
        }
    ).extend(cv.COMPONENT_SCHEMA)
)


def _final_validate(config):
    # GPIO n is ADC1 channel n-1 only on the S3 (desk_cover.cpp setup_adc_).
    from esphome.components.esp32 import get_esp32_variant
    from esphome.components.esp32.const import VARIANT_ESP32S3

    if get_esp32_variant() != VARIANT_ESP32S3:
        raise cv.Invalid("the desk component's ADC mapping is ESP32-S3 only")
    # set_duty_(0) must mean the FET is off, and 1 fully on (the stall rule
    # assumes full duty): inverting the output or its pin, min_power or
    # max_power would break both, and a power_supply could drop the rail
    # the gate driver needs while the task still thinks it drives.
    full = fv.full_config.get()
    out = full.get_config_for_path(full.get_path_for_id(config[CONF_PWM])[:-1])
    for key in (CONF_INVERTED, CONF_MIN_POWER, CONF_MAX_POWER, CONF_POWER_SUPPLY):
        if out.get(key):
            raise cv.Invalid(f"the '{CONF_PWM}' output must not set '{key}'")
    pin = out.get(CONF_PIN)
    if isinstance(pin, dict) and pin.get(CONF_INVERTED):
        raise cv.Invalid(f"the '{CONF_PWM}' output's pin must not be inverted")
    # LEDC only: set_duty_(0) from the control task must take effect at
    # once, not when the main loop next runs (slow_pwm, template). And at
    # ~20 kHz: at LEDC's 1 kHz default the period matches the winding's L/R,
    # and the 8-read current average catches a random point of the ripple.
    if out.get("platform") != "ledc":
        raise cv.Invalid(f"the '{CONF_PWM}' output must be an ledc output")
    if not 15000 <= out.get("frequency", 0) <= 40000:
        raise cv.Invalid(f"the '{CONF_PWM}' output's frequency must be 15-40 kHz")
    if isinstance(pin, dict) and pin.get(CONF_NUMBER) in (39, 40):
        raise cv.Invalid(f"the '{CONF_PWM}' output's pin must not be GPIO39/40")
    return config


FINAL_VALIDATE_SCHEMA = _final_validate


async def to_code(config):
    # desk_cover.h includes esp_adc/adc_oneshot.h; ESPHome excludes esp_adc
    # from the IDF build unless a component asks for it.
    include_builtin_idf_component("esp_adc")

    var = cg.new_Pvariable(config[CONF_ID])
    await cg.register_component(var, config)
    await cover.register_cover(var, config)

    pwm = await cg.get_variable(config[CONF_PWM])
    cg.add(var.set_pwm(pwm))

    for key, setter in (
        (CONF_RELAY_UP, var.set_relay_up),
        (CONF_RELAY_DOWN, var.set_relay_down),
        (CONF_WATCHDOG_PIN, var.set_watchdog_pin),
    ):
        pin = await cg.gpio_pin_expression(config[key])
        cg.add(setter(pin))

    if CONF_WATCHDOG_READBACK_PIN in config:
        pin = await cg.gpio_pin_expression(config[CONF_WATCHDOG_READBACK_PIN])
        cg.add(var.set_watchdog_readback_pin(pin))

    cg.add(var.set_current_channel(config[CONF_CURRENT_PIN][CONF_NUMBER]))
    cg.add(var.set_supply_channel(config[CONF_SUPPLY_PIN][CONF_NUMBER]))
    cg.add(var.set_supply_fault_v(config[CONF_SUPPLY_FAULT_V]))
    # Lets the desk stop before an OTA's flash erase stalls the control task.
    if "ota" in CORE.loaded_integrations:
        ota.request_ota_state_listeners()
    cg.add(var.set_ramp_ms(config[CONF_RAMP_UP_MS],
                           config[CONF_RAMP_DOWN_MS]))
    cg.add(var.set_settle_ms(config[CONF_SETTLE_MS]))
    cg.add(var.set_limits(config[CONF_MAX_RUN_MS], config[CONF_STALL_A],
                          config[CONF_STALL_A_DOWN], config[CONF_STALL_MS]))
