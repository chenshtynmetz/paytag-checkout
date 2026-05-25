import sys
import threading
import time
import uuid
import keyboard
from api_client import ApiClient

POLL_INTERVAL = 0.5


def startup_check(client: ApiClient) -> bool:
    print("Connecting to PayTag machine...")
    result = client.get_info()

    if not result.success:
        print(f"[ERROR] {result.error}")
        return False

    status = result.data["machine_status"]
    version = result.data.get("version", "unknown")
    print(f"Machine online — firmware {version}")

    if not status.get("reader_status"):
        print("[ERROR] RFID reader is not connected.")
        return False
    if not status.get("neutralizer_status"):
        print("[ERROR] Neutralizer is not connected.")
        return False

    print("Reader: OK  |  Neutralizer: OK")
    return True


class Session:
    def __init__(self, client: ApiClient):
        self.client = client
        self.active = False
        self._stop_event = threading.Event()
        self._thread = None
        self.transaction_number = None
        self.seen_rfids = set()
        self.accumulated_items = []

    def start(self):
        self.active = True
        self.transaction_number = f"P{uuid.uuid4().hex[:8].upper()}"
        self.seen_rfids = set()
        self.accumulated_items = []
        self._stop_event.clear()

        print(f"\n--- Session started [{self.transaction_number}] ---")
        print("Scanning items... Press S again to end session.\n")

        self._thread = threading.Thread(target=self._poll_loop, daemon=True)
        self._thread.start()

    def stop(self):
        self._stop_event.set()
        if self._thread:
            self._thread.join()
        self.active = False

    def _poll_loop(self):
        while not self._stop_event.is_set():
            result = self.client.get_items(self.transaction_number)

            if not result.success:
                print(f"\n[ERROR] {result.error}")
                self.active = False
                return

            for item in result.data.get("Items", []):
                rfid = item["RFID"]
                if rfid not in self.seen_rfids:
                    self.seen_rfids.add(rfid)
                    self.accumulated_items.append(item)
                    tag_type = "[HARD TAG]" if item.get("IsHardTag") else ""
                    print(f"  + {item['Barcode']}  RFID: {rfid}  {tag_type}".rstrip())

            self._stop_event.wait(POLL_INTERVAL)


def main():
    client = ApiClient()

    if not startup_check(client):
        sys.exit(1)

    print("\nReady. Press S to start/stop a checkout session. Ctrl+C to exit.\n")

    session = Session(client)

    def on_s():
        if not session.active:
            session.start()
        # stopping + neutralize handled in next step

    keyboard.add_hotkey("s", on_s, suppress=False)

    try:
        keyboard.wait()
    except KeyboardInterrupt:
        session.stop()
        keyboard.unhook_all()
        print("\nExiting.")
        sys.exit(0)


if __name__ == "__main__":
    main()
