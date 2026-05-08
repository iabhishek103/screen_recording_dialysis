import Foundation
import Vision
import AppKit

if CommandLine.arguments.count < 2 {
    fputs("Usage: vision_ocr.swift image-path\n", stderr)
    exit(2)
}

let imagePath = CommandLine.arguments[1]
let url = URL(fileURLWithPath: imagePath)

guard let image = NSImage(contentsOf: url),
      let tiff = image.tiffRepresentation,
      let bitmap = NSBitmapImageRep(data: tiff),
      let cgImage = bitmap.cgImage else {
    fputs("Could not load image: \(imagePath)\n", stderr)
    exit(1)
}

let request = VNRecognizeTextRequest()
request.recognitionLevel = .accurate
request.usesLanguageCorrection = false
request.minimumTextHeight = 0.008
request.recognitionLanguages = ["en-US"]

let handler = VNImageRequestHandler(cgImage: cgImage, options: [:])
try handler.perform([request])

let width = Double(cgImage.width)
let height = Double(cgImage.height)

for observation in request.results ?? [] {
    guard let candidate = observation.topCandidates(1).first else { continue }
    let box = observation.boundingBox
    let x = box.origin.x * width
    let y = (1.0 - box.origin.y - box.height) * height
    let w = box.width * width
    let h = box.height * height
    let text = candidate.string.replacingOccurrences(of: "\t", with: " ")
    print("\(String(format: "%.1f", x))\t\(String(format: "%.1f", y))\t\(String(format: "%.1f", w))\t\(String(format: "%.1f", h))\t\(String(format: "%.3f", candidate.confidence))\t\(text)")
}
