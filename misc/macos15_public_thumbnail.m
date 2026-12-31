// Standalone public AppKit/QuickLookThumbnailing test. Only reads one explicitly
// selected local file; no dependency on PadMac startup, private APIs or services.
#import <AppKit/AppKit.h>
#import <QuickLookThumbnailing/QuickLookThumbnailing.h>
#include <stdio.h>

int main(int argc, const char *argv[]) {
    if (argc != 3) return 64;
    @autoreleasepool {
        NSString *input = [NSString stringWithUTF8String:argv[1]];
        NSString *output = [NSString stringWithUTF8String:argv[2]];
        if (!input.isAbsolutePath || !output.isAbsolutePath) return 64;
        NSURL *url = [NSURL fileURLWithPath:input];
        NSNumber *regular = nil;
        if (![url getResourceValue:&regular forKey:NSURLIsRegularFileKey error:NULL] ||
            !regular.boolValue) {
            fputs("thumbnail: selected regular file required\n", stderr);
            return 3;
        }

        QLThumbnailGenerationRequest *request = [[QLThumbnailGenerationRequest alloc]
            initWithFileAtURL:url size:CGSizeMake(128, 128) scale:1
            representationTypes:QLThumbnailGenerationRequestRepresentationTypeThumbnail];
        request.iconMode = NO;
        QLThumbnailGenerator *generator = [QLThumbnailGenerator sharedGenerator];
        NSObject *lock = [NSObject new];
        __block BOOL complete = NO;
        __block NSData *png = nil;
        __block NSString *failure = nil;

        [generator generateBestRepresentationForRequest:request
            completionHandler:^(QLThumbnailRepresentation *thumbnail, NSError *error) {
                @synchronized(lock) {
                    if (error || !thumbnail ||
                        thumbnail.type != QLThumbnailRepresentationTypeThumbnail || !thumbnail.CGImage) {
                        failure = error.localizedDescription ?: @"content thumbnail unavailable";
                    } else {
                        NSBitmapImageRep *bitmap = [[NSBitmapImageRep alloc]
                            initWithCGImage:thumbnail.CGImage];
                        png = [bitmap representationUsingType:NSBitmapImageFileTypePNG properties:@{}];
                        if (!png.length) failure = @"thumbnail image did not encode";
                    }
                    complete = YES;
                }
            }];
        // Use monotonic uptime and yield to the main run loop for the callback.
        NSTimeInterval deadline = NSProcessInfo.processInfo.systemUptime + 20.0;
        BOOL done = NO;
        while (!done && NSProcessInfo.processInfo.systemUptime < deadline) {
            @synchronized(lock) { done = complete; }
            if (!done) [[NSRunLoop currentRunLoop] runUntilDate:
                [NSDate dateWithTimeIntervalSinceNow:0.02]];
        }
        @synchronized(lock) {
            done = complete;
        }
        if (!done) {
            [generator cancelRequest:request];
            fputs("thumbnail: request timed out\n", stderr);
            return 124;
        }
        if (!png || failure) {
            fprintf(stderr, "thumbnail: %s\n", failure.UTF8String ?: "no content");
            return 4;
        }
        NSError *writeError = nil;
        if (![png writeToURL:[NSURL fileURLWithPath:output]
                     options:NSDataWritingWithoutOverwriting error:&writeError]) {
            fprintf(stderr, "thumbnail: %s\n", writeError.localizedDescription.UTF8String ?: "write failed");
            return 5;
        }
        printf("content-thumbnail bytes=%lu\n", (unsigned long)png.length);
        return 0;
    }
}
