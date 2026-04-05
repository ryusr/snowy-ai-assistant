import sys
import threading
import time
from typing import Optional


class Spinner:
    def __init__(self, message: str = "Processing", delay: float = 0.1):
        self.spinner_chars = ["|", "/", "-", "\\"]
        self.delay = delay
        self.message = message
        self.running = False
        self.spinner_thread: Optional[threading.Thread] = None

    def spin(self):
        while self.running:
            for char in self.spinner_chars:
                if not self.running:
                    break
                sys.stdout.write(f"\r{char} {self.message}...")
                sys.stdout.flush()
                time.sleep(self.delay)

    def __enter__(self):
        self.running = True
        self.spinner_thread = threading.Thread(target=self.spin)
        self.spinner_thread.start()
        return self

    def __exit__(self, exc_type, exc_value, exc_traceback):
        self.running = False
        if self.spinner_thread:
            self.spinner_thread.join()

        sys.stdout.write(f"\r{' ' * (len(self.message) + 10)}\r")
        sys.stdout.flush()
