"""Static contract for the ImageCaptureCore XPC connection lifetime fix."""

from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SOURCE_PATH = ROOT / "libmachook" / "Compatibility" / "MacWSImageCaptureConnection.m"
MAKEFILE = (ROOT / "libmachook" / "Makefile").read_text()


def test_imagecapture_module_is_built() -> None:
    assert SOURCE_PATH.is_file()
    assert "Compatibility/MacWSImageCaptureConnection.m" in MAKEFILE


def test_only_imagecapture_connection_methods_are_wrapped() -> None:
    source = SOURCE_PATH.read_text()
    assert 'objc_getClass("ICDeviceManager")' in source
    assert 'sel_registerName("remoteManager")' in source
    assert 'sel_registerName("setManagerConnection:")' in source
    assert 'strcmp(remoteManagerTypes, "@16@0:8")' in source
    assert 'strcmp(setterTypes, "v24@0:8@16")' in source


def test_connection_stays_alive_during_original_remote_manager_call() -> None:
    source = SOURCE_PATH.read_text()
    remote = source[source.index("static id MacWSICRemoteManager("):
                    source.index("static void MacWSICSetManagerConnection(")]
    assert 'sel_registerName("managerConnection")' in remote
    assert "objc_retain(connection)" in remote
    assert remote.index("objc_retain(connection)") < \
        remote.index("gMacWSICOriginalRemoteManager(self, selector)")
    assert remote.index("gMacWSICOriginalRemoteManager(self, selector)") < \
        remote.index("objc_release(connection)")


def test_invalidation_setter_uses_the_same_lock() -> None:
    source = SOURCE_PATH.read_text()
    setter = source[source.index("static void MacWSICSetManagerConnection("):
                    source.index("static bool MacWSICInstallConnectionLifetimeFix(")]
    assert "pthread_mutex_lock(&gMacWSICConnectionLock)" in setter
    assert "gMacWSICOriginalSetManagerConnection(self, selector, connection)" in setter
    assert "pthread_mutex_unlock(&gMacWSICConnectionLock)" in setter
    assert "PTHREAD_MUTEX_RECURSIVE" in source


def test_fix_installs_only_after_imagecapturecore_classes_exist() -> None:
    source = SOURCE_PATH.read_text()
    assert "_dyld_register_func_for_add_image(MacWSICImageLoaded)" in source
    install = source[source.index("static bool MacWSICInstallConnectionLifetimeFix("):
                     source.index("static void MacWSICImageLoaded(")]
    assert "objc_getClass(\"ICDeviceManager\")" in install
    assert "method_setImplementation(remoteManagerMethod" in install
    assert "method_setImplementation(setterMethod" in install


if __name__ == "__main__":
    tests = [
        function for name, function in sorted(globals().items())
        if name.startswith("test_") and callable(function)
    ]
    for test in tests:
        test()
    print(f"{len(tests)} ImageCapture connection contract tests passed")
