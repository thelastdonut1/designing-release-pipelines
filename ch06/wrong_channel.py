"""A candidate that knows it is a beta, promoted byte for byte. Which feed does the customer follow?"""
import tempfile

from channels import Channel, WrongSettings, publish, settings_in


def next_update(shelf, package):
    """An installed copy reads its own settings, then asks for the channel they name."""
    channel = settings_in(package).get("channel", "stable")
    return channel, Channel(shelf, channel).now()["version"]


def main():
    with tempfile.TemporaryDirectory() as shelf:
        beta, stable = Channel(shelf, "beta", checks=()), Channel(shelf, "stable", checks=())
        publish(shelf, "2.5.0", channel="beta")            # the channel is inside the file
        beta.move("2.5.0", seen=0, day="2026-03-02")
        stable.move("2.5.0", seen=0, day="2026-03-16")
        installed = stable.package(stable.now()["version"])
        print(f"a customer installs from stable: {stable.now()['version']}")

        publish(shelf, "2.6.0", channel="beta")
        beta.move("2.6.0", seen=1, day="2026-03-23")       # next week's candidate
        channel, version = next_update(shelf, installed)
        print(f"next week it asks {channel}.json and is offered {version}")

        print("the same promotions, with the settings check switched on")
        publish(shelf, "2.7.0", updates="http://localhost:8080/larkspur")
        publish(shelf, "2.7.1", channel="beta")
        publish(shelf, "2.7.2")
        beta = Channel(shelf, "beta")
        for version in ("2.7.0", "2.7.1", "2.7.2"):
            try:
                beta.move(version, seen=len(beta.history()), day="2026-03-30")
                print(f"  {version} accepted")
            except WrongSettings as e:
                print(f"  {version} refused: {e}")


if __name__ == "__main__":
    main()
