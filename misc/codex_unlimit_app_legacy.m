// Codex Unlimit — native AppKit window using Ventura's in-process legacy WebView.
// WKWebView's out-of-process web content did not present in this chroot.
#import <Cocoa/Cocoa.h>
#import <WebKit/WebKit.h>

static NSString *const kGatewayURL = @"http://127.0.0.1:8787/";

@interface LegacyDelegate : NSObject <NSApplicationDelegate, WebFrameLoadDelegate, WebUIDelegate>
@property(nonatomic, strong) NSWindow *window;
@property(nonatomic, strong) WebView *webView;
@property(nonatomic, assign) NSInteger retries;
@end

@implementation LegacyDelegate
- (void)openGateway {
    NSURLRequest *request = [NSURLRequest requestWithURL:[NSURL URLWithString:kGatewayURL]
                                             cachePolicy:NSURLRequestReloadIgnoringLocalCacheData
                                         timeoutInterval:20.0];
    [[self.webView mainFrame] loadRequest:request];
}

- (void)applicationDidFinishLaunching:(NSNotification *)note {
    (void)note;
    self.window = [[NSWindow alloc] initWithContentRect:NSMakeRect(0, 0, 1180, 780)
                                             styleMask:NSWindowStyleMaskTitled | NSWindowStyleMaskClosable |
                                                       NSWindowStyleMaskMiniaturizable | NSWindowStyleMaskResizable
                                               backing:NSBackingStoreBuffered defer:NO];
    self.window.title = @"Codex Unlimit";
    [self.window center];
    self.webView = [[WebView alloc] initWithFrame:self.window.contentView.bounds];
    self.webView.autoresizingMask = NSViewWidthSizable | NSViewHeightSizable;
    self.webView.frameLoadDelegate = self;
    self.webView.UIDelegate = self;
    [self.webView setMaintainsBackForwardList:YES];
    [self.window.contentView addSubview:self.webView];
    [self.window makeKeyAndOrderFront:nil];
    [NSApp activateIgnoringOtherApps:YES];
    [self performSelector:@selector(openGateway) withObject:nil afterDelay:0.2];
}

- (void)webView:(WebView *)sender didFinishLoadForFrame:(WebFrame *)frame {
    (void)sender;
    if (frame == [self.webView mainFrame]) self.window.title = @"Codex Unlimit";
}

- (void)webView:(WebView *)sender didFailLoadWithError:(NSError *)error forFrame:(WebFrame *)frame {
    (void)sender; (void)error;
    if (frame != [self.webView mainFrame]) return;
    self.retries += 1;
    self.window.title = [NSString stringWithFormat:@"Codex Unlimit — starting gateway (%ld)", (long)self.retries];
    [self performSelector:@selector(openGateway) withObject:nil afterDelay:1.5];
}

- (void)webView:(WebView *)sender didFailProvisionalLoadWithError:(NSError *)error forFrame:(WebFrame *)frame {
    [self webView:sender didFailLoadWithError:error forFrame:frame];
}

- (BOOL)applicationShouldTerminateAfterLastWindowClosed:(NSApplication *)sender { (void)sender; return YES; }
@end

int main(int argc, const char *argv[]) {
    (void)argc; (void)argv;
    @autoreleasepool {
        NSApplication *app = [NSApplication sharedApplication];
        [app setActivationPolicy:NSApplicationActivationPolicyRegular];
        LegacyDelegate *delegate = [[LegacyDelegate alloc] init];
        app.delegate = delegate;
        [app run];
    }
    return 0;
}
