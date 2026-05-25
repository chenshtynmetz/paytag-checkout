import sys
from api_client import ApiClient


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


def main():
    client = ApiClient()

    if not startup_check(client):
        sys.exit(1)

    print("\nReady. Press S to start/stop a checkout session. Ctrl+C to exit.\n")


if __name__ == "__main__":
    main()
