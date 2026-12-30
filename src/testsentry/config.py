import os


def load_config():
    try:
        import tomllib
    except ImportError:
        import tomli as tomllib
    path = "pyproject.toml"
    if not os.path.exists(path):
        return {}
    with open(path, "rb") as fh:
        data = tomllib.load(fh)
    return data.get("tool", {}).get("testsentry", {})
