"""How a storage console turns a flat list of names into folders."""


def console_view(names, prefix=""):
    inside = [name[len(prefix):] for name in names if name.startswith(prefix)]
    folders = {rest.split("/")[0] + "/" for rest in inside if "/" in rest}
    return sorted(folders) + sorted(rest for rest in inside if "/" not in rest)


if __name__ == "__main__":
    names = ["larkspur/2.4.0/setup.exe", "larkspur/2.4.1", "larkspur/2.4.1/notes.txt",
             "larkspur/2.4.1/setup.exe", "larkspur/latest.json"]
    for prefix in ("", "larkspur/", "larkspur/2.4.1/", "larkspur/2."):
        print(f"{prefix or '(top)':18}", console_view(names, prefix))
