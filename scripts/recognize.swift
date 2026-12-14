import Foundation
import Vision

let request = VNRecognizeTextRequest()
request.recognitionLevel = .accurate
request.recognitionLanguages = ["zh-Hans", "en-US"]
request.usesLanguageCorrection = true
let image = FileHandle.standardInput.readDataToEndOfFile()
try VNImageRequestHandler(data: image, options: [:]).perform([request])
for observation in request.results ?? [] {
    if let line = observation.topCandidates(1).first, line.confidence >= 0.32 {
        print(line.string)
    }
}
