// Turns a folder of photos into a textured OBJ with Apple Object Capture.
// Prints one event per line: PROGRESS, WARNING, ERROR, INFO or DONE.
// Exits with 0 only if the model was written.

import Foundation
import RealityKit

setvbuf(stdout, nil, _IOLBF, 0)

func fail(_ message: String) -> Never {
    print("ERROR \(message)")
    exit(1)
}

let usage = """
    usage: HoldPhotogrammetry <photos-dir> <output-dir> \
    [--detail preview|reduced|medium|full|raw] [--sensitivity normal|high] \
    [--sequential] [--no-masking]
    """

var positional: [String] = []
var detail = PhotogrammetrySession.Request.Detail.medium
var configuration = PhotogrammetrySession.Configuration()

var arguments = Array(CommandLine.arguments.dropFirst())
while !arguments.isEmpty {
    let argument = arguments.removeFirst()
    switch argument {
    case "--detail":
        switch arguments.isEmpty ? "" : arguments.removeFirst() {
        case "preview": detail = .preview
        case "reduced": detail = .reduced
        case "medium": detail = .medium
        case "full": detail = .full
        case "raw": detail = .raw
        default: fail(usage)
        }
    case "--sensitivity":
        switch arguments.isEmpty ? "" : arguments.removeFirst() {
        case "normal": configuration.featureSensitivity = .normal
        case "high": configuration.featureSensitivity = .high
        default: fail(usage)
        }
    case "--sequential": configuration.sampleOrdering = .sequential
    case "--no-masking": configuration.isObjectMaskingEnabled = false
    default:
        if argument.hasPrefix("--") { fail(usage) }
        positional.append(argument)
    }
}
guard positional.count == 2 else { fail(usage) }
guard PhotogrammetrySession.isSupported else {
    fail("this Mac's hardware does not support Object Capture")
}

let input = URL(fileURLWithPath: positional[0], isDirectory: true)
let output = URL(fileURLWithPath: positional[1], isDirectory: true)

do {
    let session = try PhotogrammetrySession(input: input, configuration: configuration)
    try session.process(requests: [.modelFile(url: output, detail: detail)])

    var requestFailure: String?
    var lastPercent = -10
    for try await event in session.outputs {
        switch event {
        case .requestProgress(_, let fraction):
            let percent = Int(fraction * 100)
            if percent >= lastPercent + 10 {
                lastPercent = percent
                print("PROGRESS \(percent)%")
            }
        case .requestError(_, let error):
            requestFailure = String(describing: error)
        case .invalidSample(let id, let reason):
            print("WARNING photo \(id) cannot be used: \(reason)")
        case .skippedSample(let id):
            print("WARNING photo \(id) was skipped")
        case .automaticDownsampling:
            print("WARNING photos were downsampled because of limited memory")
        case .processingCancelled:
            fail("processing was cancelled")
        case .processingComplete:
            if let requestFailure { fail(requestFailure) }
            print("DONE")
            exit(0)
        default:
            break
        }
    }
    fail(requestFailure ?? "the session ended before the model was finished")
} catch {
    fail(String(describing: error))
}
