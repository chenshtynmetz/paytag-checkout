import sys
import threading
import uuid
import keyboard
from api_client import ApiClient, TIMEOUT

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
            self._thread.join(timeout=TIMEOUT + 1)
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


def neutralize_and_report(client: ApiClient, session: Session):
    items = session.accumulated_items

    if not items:
        print("\n--- Session ended — no items scanned ---\n")
        return

    hard_tags = [i for i in items if i.get("IsHardTag")]
    soft_tags = [i for i in items if not i.get("IsHardTag")]

    if hard_tags:
        print(f"\n[!] {len(hard_tags)} hard tag(s) require physical removal:")
        for item in hard_tags:
            print(f"    - {item['Barcode']}  RFID: {item['RFID']}")

    if not soft_tags:
        print("No soft tags to neutralize.")
        print("--- Session ended ---\n")
        return

    print(f"\nNeutralizing {len(soft_tags)} item(s)...")
    result = client.neutralize(session.transaction_number, soft_tags)

    if not result.success:
        print(f"[ERROR] Neutralize failed: {result.error}")
        print("--- Session ended with errors ---\n")
        return

    data = result.data
    neutralized = data.get("NeutralizedRFItems", [])
    failed = data.get("FailedRFItems", [])

    if neutralized:
        print(f"  OK  {len(neutralized)} item(s) neutralized:")
        for item in neutralized:
            print(f"      - {item['Barcode']}  RFID: {item['RFID']}")
    if failed:
        print(f"  FAIL  {len(failed)} item(s) NOT neutralized:")
        for item in failed:
            print(f"      - {item['Barcode']}  RFID: {item['RFID']}")
        print("--- Session ended with partial failure ---\n")
    else:
        print("--- Session complete ---\n")


def main():
    client = ApiClient()

    if not startup_check(client):
        sys.exit(1)

    print("\nReady. Press S to start/stop a checkout session. Ctrl+C to exit.\n")

    session = Session(client)

    def on_s():
        if not session.active:
            session.start()
        else:
            session.stop()
            neutralize_and_report(client, session)

    keyboard.add_hotkey("s", on_s, suppress=False)

    try:
        keyboard.wait()
    except KeyboardInterrupt:
        pass
    finally:
        if session.active:
            session.stop()
        keyboard.unhook_all()
        print("\nExiting.")
        sys.exit(0)


if __name__ == "__main__":
    main()
