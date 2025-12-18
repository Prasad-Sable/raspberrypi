import time
import threading
from typing import Optional

from loguru import logger

try:  # pragma: no cover - optional
    import config  # type: ignore
except Exception:  # pragma: no cover
    config = None

try:  # pragma: no cover - hardware specific
    import RPi.GPIO as GPIO  # type: ignore

    _GPIO_AVAILABLE = True
except (ImportError, RuntimeError):  # pragma: no cover - running off Pi
    GPIO = None
    _GPIO_AVAILABLE = False


class HardwareController:
    """Buzzer + MQ3 wrapper with simulation fallback."""

    def __init__(self, buzzer_pin: Optional[int] = None, mq3_pin: Optional[int] = None, simulate: Optional[bool] = None):
        self.buzzer_pin = buzzer_pin if buzzer_pin is not None else getattr(config, "BUZZER_PIN", 17)
        self.mq3_pin = mq3_pin if mq3_pin is not None else getattr(config, "MQ3_PIN", 27)
        self.simulate = simulate if simulate is not None else not _GPIO_AVAILABLE

        try:
            self._setup_gpio()
        except Exception as exc:  # pragma: no cover - runtime hardware errors
            # Don't spam terminal; this is logged to file.
            logger.warning("GPIO init failed ({}); falling back to simulation.", exc)
            self.simulate = True

        if self.simulate:
            # Important: log only after app config has set log sinks.
            logger.info("HardwareController in simulation mode (GPIO unavailable).")

    def _setup_gpio(self) -> None:
        if self.simulate:
            return

        assert GPIO is not None  # for type checkers
        GPIO.setmode(GPIO.BCM)
        GPIO.setwarnings(False)
        GPIO.setup(self.buzzer_pin, GPIO.OUT, initial=GPIO.LOW)
        # MQ3 with pull-down to avoid floating input
        GPIO.setup(self.mq3_pin, GPIO.IN, pull_up_down=GPIO.PUD_DOWN)
        logger.info("GPIO initialized: buzzer_pin={} mq3_pin={} (pull-down)", self.buzzer_pin, self.mq3_pin)

    def beep(self, duration: float = 0.5) -> None:
        """Non-blocking beep - runs in background thread"""
        def _beep_thread():
            if self.simulate:
                logger.warning("🔔 BUZZER ALERT (simulated) - duration: {}s", duration)
                time.sleep(duration)
                return

            assert GPIO is not None
            GPIO.output(self.buzzer_pin, GPIO.HIGH)
            time.sleep(duration)
            GPIO.output(self.buzzer_pin, GPIO.LOW)
        
        # Run beep in background thread so it doesn't block camera
        thread = threading.Thread(target=_beep_thread, daemon=True)
        thread.start()

    def read_mq3(self) -> bool:
        """Return True when alcohol detected (digital high)."""
        # Check if MQ3 is enabled in config
        if config and not getattr(config, "MQ3_ENABLED", True):
            return False
            
        if self.simulate:
            return False

        assert GPIO is not None
        return bool(GPIO.input(self.mq3_pin))

    # Compatibility shim for older code
    def is_alcohol_detected(self) -> bool:
        return self.read_mq3()

    def cleanup(self) -> None:
        if self.simulate or GPIO is None:
            return
        GPIO.cleanup()

