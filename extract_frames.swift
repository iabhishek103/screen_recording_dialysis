import Foundation
import AVFoundation
import AppKit

if CommandLine.arguments.count < 4 {
    fputs("Usage: extract_frames.swift video-path output-dir seconds [seconds...]\n", stderr)
    exit(2)
}

let videoPath = CommandLine.arguments[1]
let outputDir = URL(fileURLWithPath: CommandLine.arguments[2], isDirectory: true)
let seconds = CommandLine.arguments.dropFirst(3).compactMap(Double.init)
let asset = AVAsset(url: URL(fileURLWithPath: videoPath))
let generator = AVAssetImageGenerator(asset: asset)
generator.appliesPreferredTrackTransform = true
generator.requestedTimeToleranceBefore = .zero
generator.requestedTimeToleranceAfter = .zero

try FileManager.default.createDirectory(at: outputDir, withIntermediateDirectories: true)

let duration = CMTimeGetSeconds(asset.duration)
print("duration_seconds\t\(String(format: "%.3f", duration))")

for second in seconds {
    let time = CMTime(seconds: second, preferredTimescale: 600)
    do {
        let cgImage = try generator.copyCGImage(at: time, actualTime: nil)
        let bitmap = NSBitmapImageRep(cgImage: cgImage)
        guard let data = bitmap.representation(using: .png, properties: [:]) else {
            fputs("Could not encode frame at \(second)s\n", stderr)
            continue
        }
        let safeSecond = String(format: "%06.2f", second).replacingOccurrences(of: ".", with: "_")
        let outputURL = outputDir.appendingPathComponent("frame_\(safeSecond)s.png")
        try data.write(to: outputURL)
        print("frame\t\(String(format: "%.2f", second))\t\(outputURL.path)")
    } catch {
        fputs("Could not extract frame at \(second)s: \(error)\n", stderr)
    }
}
