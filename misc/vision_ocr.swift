import Foundation
import ImageIO
import Vision

// Standalone on a supported Mac. Never opens an implicit system or device image.
func fail(_ message: String, _ code: Int32) -> Never {
    FileHandle.standardError.write(Data("vision_ocr: \(message)\n".utf8))
    exit(code)
}

let usage = """
usage: vision_ocr.swift [--json] [--languages <comma-separated codes>] [--] <image>
       vision_ocr.swift --list-languages
"""
var arguments = Array(CommandLine.arguments.dropFirst())
if arguments == ["--help"] {
    print(usage)
    exit(0)
}
let request = VNRecognizeTextRequest()
request.recognitionLevel = .accurate
request.usesLanguageCorrection = false

// Query the actual request's supported languages on this supported Mac.
// Never pretend an unavailable model will recognize the requested language.
func supportedLanguages() -> [String] {
    do { return try request.supportedRecognitionLanguages() }
    catch { fail("language query failed: \(error)", 4) }
}
if arguments == ["--list-languages"] {
    do {
        let data = try JSONSerialization.data(withJSONObject: supportedLanguages().sorted())
        FileHandle.standardOutput.write(data)
        FileHandle.standardOutput.write(Data("\n".utf8))
        exit(0)
    } catch {
        fail(String(describing: error), 4)
    }
}

var jsonOutput = false
var languages: [String]? = nil
var endOfOptions = false
while let option = arguments.first, option.hasPrefix("-") {
    arguments.removeFirst()
    if option == "--" {
        endOfOptions = true
        break
    } else if option == "--json", !jsonOutput {
        jsonOutput = true
    } else if option == "--languages", languages == nil, !arguments.isEmpty {
        let raw = arguments.removeFirst()
        let codes = raw.components(separatedBy: ",")
        guard !codes.isEmpty, codes.count <= 16,
              codes.allSatisfy({ !$0.isEmpty && $0.count <= 32 }),
              Set(codes).count == codes.count else { fail("invalid language list", 2) }
        languages = codes
    } else {
        fail(usage, 2)
    }
}
guard arguments.count == 1,
      !arguments[0].isEmpty,
      endOfOptions || !arguments[0].hasPrefix("-") else {
    fail(usage, 2)
}
if let codes = languages {
    let supported = Set(supportedLanguages())
    for code in codes where !supported.contains(code) {
        fail("unsupported recognition language: \(code)", 2)
    }
    if codes.contains("zh-Hans") || codes.contains("zh-Hant") {
        // Vision supports only English as the other language paired with Chinese.
        guard codes[0] == "zh-Hans" || codes[0] == "zh-Hant",
              codes.allSatisfy({ $0 == "zh-Hans" || $0 == "zh-Hant" ||
                                 $0.hasPrefix("en-") || $0 == "en" }) else {
            fail("Chinese must be first and may only be paired with English", 2)
        }
    }
    request.recognitionLanguages = codes
}

let url = URL(fileURLWithPath: arguments[0])
let maxFileBytes = 128 * 1024 * 1024
let maxPixels = 64_000_000
guard let properties = try? url.resourceValues(forKeys: [.isRegularFileKey, .fileSizeKey]),
      properties.isRegularFile == true,
      let fileSize = properties.fileSize, fileSize > 0, fileSize <= maxFileBytes,
      let source = CGImageSourceCreateWithURL(url as CFURL, nil),
      CGImageSourceGetCount(source) > 0,
      let metadata = CGImageSourceCopyPropertiesAtIndex(source, 0, nil) as? [String: Any],
      let width = (metadata[kCGImagePropertyPixelWidth as String] as? NSNumber)?.intValue,
      let height = (metadata[kCGImagePropertyPixelHeight as String] as? NSNumber)?.intValue,
      width > 0, height > 0, width <= maxPixels / height,
      let cgImage = CGImageSourceCreateImageAtIndex(source, 0, nil) else {
    fail("failed to decode image or image exceeds limits", 3)
}

// Preserve the intended orientation indicated by EXIF instead of converting
// through an intermediate TIFF bitmap. Bounding boxes remain normalized in
// Vision's coordinate system for the oriented image.
let orientationValue = (metadata[kCGImagePropertyOrientation as String] as? NSNumber)?.uint32Value ?? 1
let orientation = CGImagePropertyOrientation(rawValue: orientationValue) ?? .up

do {
    try VNImageRequestHandler(cgImage: cgImage, orientation: orientation, options: [:]).perform([request])
    if jsonOutput {
        var items: [[String: Any]] = []
        for observation in request.results ?? [] {
            if let candidate = observation.topCandidates(1).first {
                let box = observation.boundingBox
                items.append([
                    "text": candidate.string,
                    "x": box.origin.x,
                    "y": box.origin.y,
                    "width": box.size.width,
                    "height": box.size.height,
                ])
            }
        }
        let data = try JSONSerialization.data(withJSONObject: items, options: [.sortedKeys])
        FileHandle.standardOutput.write(data)
        FileHandle.standardOutput.write(Data("\n".utf8))
    } else {
        for observation in request.results ?? [] {
            if let candidate = observation.topCandidates(1).first {
                print(candidate.string)
            }
        }
    }
} catch {
    fail(String(describing: error), 4)
}
