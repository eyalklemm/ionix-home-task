import project.impl
import project.lib


def test_packages_importable() -> None:
    assert project.lib.__name__ == "project.lib"
    assert project.impl.__name__ == "project.impl"
