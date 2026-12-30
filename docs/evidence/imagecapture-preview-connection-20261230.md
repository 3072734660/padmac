# Preview image open crash: ImageCaptureCore connection lifetime (2026-12-30)

Device: iPad13,5, iPadOS 16.3.1 (20D67), Ventura 13.4 userspace.

## Symptom

Opening a PNG through hostd with Preview did not show a document window. The
Preview log contained:

```text
-[NSPSMatrix makeIdentity]: unrecognized selector sent to instance 0x...
```

Hostd later reaped Preview with `signal-11`; no macOS CrashReporter report was
written under the chroot.

## Rejected explanation: the NSPSMatrix log is not fatal

`NSPSMatrix` comes from AppKit. A standalone runtime probe confirmed
`instancesRespondToSelector:@selector(makeIdentity)` is true and a direct call
returns. lldb showed the implementation is
`-[NSPSMatrix(ImageKitAndAnnotationKitAreUsingThisSigh) makeIdentity]` in
AppKit; it calls `doesNotRecognizeSelector:` inside a try/catch and then calls
`reset`. The log is therefore an internally caught compatibility path, not the
SIGSEGV cause.

## Actual crash

Attaching lldb to Preview before the crash produced this crashed thread:

```text
frame #0: libobjc.A.dylib`objc_retain + 16
frame #1: Foundation`-[_NSXPCDistantObject _initWithConnection:proxyNumber:generationCount:interface:options:error:] + 72
frame #2: Foundation`-[NSXPCConnection remoteObjectProxyWithErrorHandler:] + 60
frame #3: ImageCaptureCore`-[ICDeviceManager remoteManager] + 120
frame #4: ImageCaptureCore`__32-[ICDeviceManager getDeviceList]_block_invoke + 44
```

`objc_retain` received the `connection` argument with NULL `isa` and stopped at
`EXC_BAD_ACCESS (code=1, address=0x20)`.

Runtime type encodings from the device:

```text
remoteManager          @16@0:8
getDeviceList          v16@0:8
setManagerConnection:  v24@0:8@16
managerConnection      @16@0:8
```

Disassembly of ImageCaptureCore on the device:

- `-[ICDeviceManager remoteManager]` loads `_managerConnection` without
  retaining it before calling `remoteObjectProxyWithErrorHandler:`.
- `-[ICDeviceManager openRemoteDeviceManager]` installs invalidation and
  interruption handlers; its invalidation block calls
  `setManagerConnection:nil`.
- `-[PTPCameraDeviceManager deviceManagerConnection]` creates an NSXPCConnection
  to `com.apple.ptpcamerad`; `-[MSCameraDeviceManager deviceManagerConnection]`
  creates one to `com.apple.mscamerad-xpc`.

Those macOS ImageCapture XPC services are not available in the chroot, so the
connection invalidates immediately. The invalidation handler on one queue can
release the nonatomic connection while `getDeviceList`'s background block is
inside `remoteManager` on another queue. Foundation then tries to retain the
freed connection for `_NSXPCDistantObject`.

## Fix

Added `libmachook/Compatibility/MacWSImageCaptureConnection.m`:

- Installs only after ImageCaptureCore provides `ICDeviceManager`; no unrelated
  process is changed.
- Verifies the exact Objective-C type encodings before replacing methods.
- Wraps `remoteManager` and `setManagerConnection:` with one recursive lock.
- Retains the current `managerConnection` across the original `remoteManager`
  call and releases it afterward.
- Does not fabricate devices, change XPC service names, or suppress errors.
  If the camera services are available, the original protocol behavior is
  preserved; when unavailable, invalidation is handled without a use-after-free.

The module is included in `libmachook/Makefile`. Static contract tests are in
`misc/test_imagecapture_connection_contract.py`.

## Validation

- `python3 padmac/misc/test_imagecapture_connection_contract.py`: 5 tests passed.
- `python3 padmac/misc/test_host_background_power_contract.py`: 19 tests passed
  (existing hostd keepalive change).
- Built on device with `misc/build_on_ios.sh --fast-force`; both thin slices
  build and install successfully.
- Installed libmachook hashes after the fix:
  - arm64e: `e5d7380e05dbddfbbe621b012fcc229487fae1e03e54320f137895f1cadd2c9f`
  - arm64:  `ea77118d8642b5baf34122dbbab4cbfed6c47febdf32a07e86596785e8e7547a`
- Both host and rootfs copies contain the ImageCapture marker.
- Fresh Preview PID 48099 launched through hostd and logged
  `#### MACWS-IMAGECAPTURE connection lifetime fix installed pid=48099`.
- The `原生画面.png` document window opened and remained displayed. Preview
  stayed alive for more than 2 minutes 30 seconds; before the fix it died with
  `signal-11` at about 60 seconds. Hostd recorded no reap for PID 48099 and no
  new Preview crash report appeared.
- A fresh arm64 chroot smoke process exited 0 after the install.

## Remaining limitation

The macOS camera/scanner XPC services (`com.apple.ptpcamerad`,
`com.apple.mscamerad-xpc`) remain unsupported in the chroot. Camera/scanner
import in Preview is therefore not expected to work. This change fixes the
preview crash caused by their failed connection lifecycle, not camera capture.
