"""ESPHome external component: Slangerup desk drive.

Exposes the desk as a `cover`, so Home Assistant gets open/close/stop for
free (position waits for phase 2 sensing, README §7.3). All motion
control happens in a fixed-rate FreeRTOS task in desk_cover.cpp, not in ESPHome's cooperative main loop.
"""
import esphome.codegen as cg
import esphome.config_validation as cv
from esphome import pins
import esphome.final_validate as fv
from esphome.components import cover, output
from esphome.components.esp32 import include_builtin_idf_component
from esphome.const import CONF_ID, CONF_INVERTED, CONF_MAX_POWER, CONF_MIN_POWER

AUTO_LOAD = ["cover"]

desk_ns = cg.esphome_ns.namespace("desk")
DeskCover = desk_ns.class_("DeskCover", cover.Cover, cg.Component)

CONF_PWM = "pwm"
CONF_RELAY_UP = "relay_up"
CONF_RELAY_DOWN = "relay_down"
CONF_WATCHDOG_PIN = "watchdog_pin"
CONF_CURRENT_PIN = "current_pin"
CONF_RAMP_UP_MS = "ramp_up_ms"
CONF_RAMP_DOWN_MS = "ramp_down_ms"
CONF_SETTLE_MS = "settle_ms"
CONF_MAX_RUN_MS = "max_run_ms"
CONF_STALL_A = "stall_current"
CONF_STALL_MS = "stall_ms"



def _not_inverted(value):
    # The board drives these active-high: inverted relay pins would make
    # IDLE energise both coils (no brake at rest), and an inverted kick
    # pin changes nothing but invites confusion.
    if value.get(CONF_INVERTED):
        raise cv.Invalid("must not be inverted: this board drives it active-high")
    return value


OUTPUT_PIN = cv.All(pins.gpio_output_pin_schema, _not_inverted)

CONFIG_SCHEMA = (
    cover.cover_schema(DeskCover).extend(
        {
            # hardware
            cv.Required(CONF_PWM): cv.use_id(output.FloatOutput),
            cv.Required(CONF_RELAY_UP): OUTPUT_PIN,
            cv.Required(CONF_RELAY_DOWN): OUTPUT_PIN,
            cv.Required(CONF_WATCHDOG_PIN): OUTPUT_PIN,
            # ADC1 only (GPIO1-10 on the S3): ADC2 is unusable with WiFi on.
            cv.Required(CONF_CURRENT_PIN): cv.int_range(min=1, max=10),
            # motion
            # Floors: a ramp under ~50 ms is no soft start, and settle_ms is
            # the relay sequencing rule's current-decay time (README §4.5).
            # Ceilings: a ramp is a soft start, not a slow mode; C4's ripple
            # rating assumes partial duty lasts under a second or so.
            cv.Optional(CONF_RAMP_UP_MS, default=500): cv.int_range(min=50, max=2000),
            cv.Optional(CONF_RAMP_DOWN_MS, default=300): cv.int_range(min=50, max=2000),
            cv.Optional(CONF_SETTLE_MS, default=50): cv.int_range(min=50),
            # safety
            # Full travel is ~20 s at the nominal 25 mm/s, slower under load.
            # At most the 2 min duty-cycle budget, or no move could start.
            cv.Optional(CONF_MAX_RUN_MS, default=35000): cv.int_range(min=1000, max=120000),
            # Just under the 1.8 A supply limit, which caps motor current at
            # full duty - see desk_cover.cpp RUNNING and README §7.2.
            # Bounded by the supply's limit; 0 would fault every tick.
            cv.Optional(CONF_STALL_A, default=1.7): cv.float_range(min=0.5, max=1.8),
            cv.Optional(CONF_STALL_MS, default=300): cv.int_range(min=50),
        }
    ).extend(cv.COMPONENT_SCHEMA)
)


def _final_validate(config):
    # set_duty_(0) must mean the FET is off, and 1 fully on (the stall rule
    # assumes full duty): inverted, min_power or max_power on the PWM
    # output would break both.
    full = fv.full_config.get()
    out = full.get_config_for_path(full.get_path_for_id(config[CONF_PWM])[:-1])
    for key in (CONF_INVERTED, CONF_MIN_POWER, CONF_MAX_POWER):
        if out.get(key):
            raise cv.Invalid(f"the '{CONF_PWM}' output must not set '{key}'")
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

    cg.add(var.set_current_channel(config[CONF_CURRENT_PIN]))
    cg.add(var.set_ramp_ms(config[CONF_RAMP_UP_MS],
                           config[CONF_RAMP_DOWN_MS]))
    cg.add(var.set_settle_ms(config[CONF_SETTLE_MS]))
    cg.add(var.set_limits(config[CONF_MAX_RUN_MS], config[CONF_STALL_A],
                          config[CONF_STALL_MS]))
