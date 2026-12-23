import Foundation
import Vision
let input = FileHandle.standardInput.readDataToEndOfFile()
let request = VNRecognizeTextRequest()
request.recognitionLevel = .accurate
request.usesLanguageCorrection = false
guard let supported = try? request.supportedRecognitionLanguages() else { exit(2) }
let arabic = CommandLine.arguments.last == "arabic"
let languages = supported.filter { $0.hasPrefix("ar") || $0.hasPrefix("fa") }
if arabic && languages.isEmpty { exit(2) }
request.recognitionLanguages = arabic ? languages : ["en-US"]
do { try VNImageRequestHandler(data: input).perform([request]) } catch { exit(2) }
let lines = (request.results ?? []).sorted { $0.boundingBox.midY > $1.boundingBox.midY }
for row in lines {
    if let text = row.topCandidates(1).first?.string { print(text) }
}
