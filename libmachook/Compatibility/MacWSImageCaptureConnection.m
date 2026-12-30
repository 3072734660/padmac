#import <objc/message.h>
#import <objc/runtime.h>

#import <mach-o/dyld.h>

#include <pthread.h>
#include <stdatomic.h>
#include <stdio.h>
#include <string.h>
#include <unistd.h>

// libobjc exports these ARC runtime entry points, but the public SDK headers
// used by the on-device Theos build do not declare them.
extern id objc_retain(id value);
extern void objc_release(id value);

// ImageCaptureCore creates its camera-manager NSXPCConnection and installs an
// invalidation handler that clears the nonatomic managerConnection property.
// Under MacWS the macOS ptpcamerad/mscamerad XPC services are not available, so
// that invalidation can run immediately while another queue calls remoteManager.
// The stock remoteManager loads _managerConnection without retaining it before
// calling NSXPCConnection's remoteObjectProxyWithErrorHandler:, so the clear can
// release the connection before Foundation retains it for _NSXPCDistantObject.
//
// Runtime witness in Preview (2026-12-30): background
// __32-[ICDeviceManager getDeviceList]_block_invoke -> remoteManager ->
// remoteObjectProxyWithErrorHandler -> -[_NSXPCDistantObject
// _initWithConnection:...] trapped in objc_retain at offset +16 with x0 pointing
// at an NSXPCConnection whose isa had been cleared. Disassembly of
// -[ICDeviceManager remoteManager] at ImageCaptureCore+295408 shows the
// non-retaining ivar load; the openRemoteDeviceManager invalidation block at
// ImageCaptureCore+296792 calls setManagerConnection:nil.
//
// Serialize the getter/use with the setter and retain the exact connection
// across the original call. This restores the ownership invariant without
// changing the XPC service, interface, message, or fallback behavior.

typedef id (*MacWSICRemoteManagerMethod)(id, SEL);
typedef void (*MacWSICSetManagerConnectionMethod)(id, SEL, id);

static pthread_mutex_t gMacWSICConnectionLock;
static pthread_once_t gMacWSICConnectionLockOnce = PTHREAD_ONCE_INIT;
static MacWSICRemoteManagerMethod gMacWSICOriginalRemoteManager;
static MacWSICSetManagerConnectionMethod
    gMacWSICOriginalSetManagerConnection;
static _Atomic bool gMacWSICConnectionHookInstalled;

static void MacWSICInitializeConnectionLock(void) {
    pthread_mutexattr_t attributes;
    pthread_mutexattr_init(&attributes);
    pthread_mutexattr_settype(&attributes, PTHREAD_MUTEX_RECURSIVE);
    pthread_mutex_init(&gMacWSICConnectionLock, &attributes);
    pthread_mutexattr_destroy(&attributes);
}

static id MacWSICRemoteManager(id self, SEL selector) {
    pthread_mutex_lock(&gMacWSICConnectionLock);
    id connection = ((id (*)(id, SEL))objc_msgSend)(
        self, sel_registerName("managerConnection"));
    if (connection) connection = objc_retain(connection);
    id result = gMacWSICOriginalRemoteManager(self, selector);
    if (connection) objc_release(connection);
    pthread_mutex_unlock(&gMacWSICConnectionLock);
    return result;
}

static void MacWSICSetManagerConnection(id self, SEL selector, id connection) {
    pthread_mutex_lock(&gMacWSICConnectionLock);
    gMacWSICOriginalSetManagerConnection(self, selector, connection);
    pthread_mutex_unlock(&gMacWSICConnectionLock);
}

static bool MacWSICInstallConnectionLifetimeFix(void) {
    if (atomic_load_explicit(&gMacWSICConnectionHookInstalled,
                             memory_order_acquire)) {
        return true;
    }
    pthread_once(&gMacWSICConnectionLockOnce,
                 MacWSICInitializeConnectionLock);
    pthread_mutex_lock(&gMacWSICConnectionLock);
    if (atomic_load_explicit(&gMacWSICConnectionHookInstalled,
                             memory_order_acquire)) {
        pthread_mutex_unlock(&gMacWSICConnectionLock);
        return true;
    }

    Class managerClass = objc_getClass("ICDeviceManager");
    SEL remoteManagerSelector = sel_registerName("remoteManager");
    SEL setterSelector = sel_registerName("setManagerConnection:");
    Method remoteManagerMethod = managerClass
        ? class_getInstanceMethod(managerClass, remoteManagerSelector)
        : NULL;
    Method setterMethod = managerClass
        ? class_getInstanceMethod(managerClass, setterSelector)
        : NULL;
    const char *remoteManagerTypes = remoteManagerMethod
        ? method_getTypeEncoding(remoteManagerMethod) : NULL;
    const char *setterTypes = setterMethod
        ? method_getTypeEncoding(setterMethod) : NULL;
    if (!managerClass ||
        !remoteManagerMethod || !remoteManagerTypes ||
        strcmp(remoteManagerTypes, "@16@0:8") != 0 ||
        !setterMethod || !setterTypes ||
        strcmp(setterTypes, "v24@0:8@16") != 0) {
        // ImageCaptureCore may simply not be loaded in this process. Do not
        // log on every unrelated image callback; only report a malformed
        // implementation when the class itself is present.
        if (managerClass) {
            dprintf(STDERR_FILENO,
                    "#### MACWS-IMAGECAPTURE unavailable class=%p "
                    "remote=%p types=%s setter=%p types=%s\n",
                    (void *)managerClass, (void *)remoteManagerMethod,
                    remoteManagerTypes ?: "(nil)",
                    (void *)setterMethod, setterTypes ?: "(nil)");
        }
        pthread_mutex_unlock(&gMacWSICConnectionLock);
        return false;
    }

    gMacWSICOriginalRemoteManager =
        (MacWSICRemoteManagerMethod)method_getImplementation(
            remoteManagerMethod);
    gMacWSICOriginalSetManagerConnection =
        (MacWSICSetManagerConnectionMethod)method_getImplementation(
            setterMethod);
    if (!gMacWSICOriginalRemoteManager ||
        !gMacWSICOriginalSetManagerConnection) {
        pthread_mutex_unlock(&gMacWSICConnectionLock);
        return false;
    }
    method_setImplementation(remoteManagerMethod,
                             (IMP)MacWSICRemoteManager);
    method_setImplementation(setterMethod,
                             (IMP)MacWSICSetManagerConnection);
    atomic_store_explicit(&gMacWSICConnectionHookInstalled, true,
                          memory_order_release);
    dprintf(STDERR_FILENO,
            "#### MACWS-IMAGECAPTURE connection lifetime fix installed "
            "pid=%d\n", getpid());
    pthread_mutex_unlock(&gMacWSICConnectionLock);
    return true;
}

static void MacWSICImageLoaded(const struct mach_header *header,
                               intptr_t slide) {
    (void)header;
    (void)slide;
    (void)MacWSICInstallConnectionLifetimeFix();
}

__attribute__((constructor))
static void MacWSInstallImageCaptureCompatibility(void) {
    (void)MacWSICInstallConnectionLifetimeFix();
    _dyld_register_func_for_add_image(MacWSICImageLoaded);
}
