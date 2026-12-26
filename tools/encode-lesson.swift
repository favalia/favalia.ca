// Re-encodes a lesson video WITH its sound for the web: H.264 at 30 frames a second, AAC, fast start.
//
//   swift tools/encode-lesson.swift <in> <out.mp4> <width> <kbps>
import AVFoundation

let a = CommandLine.arguments
guard a.count == 5, let width = Int(a[3]), let kbps = Int(a[4]) else { print("usage: encode-lesson.swift <in> <out.mp4> <width> <kbps>"); exit(1) }
let src = AVURLAsset(url: URL(fileURLWithPath: a[1])), dst = URL(fileURLWithPath: a[2])
try? FileManager.default.removeItem(at: dst)

let video = try await src.loadTracks(withMediaType: .video)[0], audio = try await src.loadTracks(withMediaType: .audio)[0]
let size = try await video.load(.naturalSize)
let w = width - width % 2
var h = Int((Double(w) * size.height / size.width).rounded()); h -= h % 2

let reader = try AVAssetReader(asset: src)
let vOut = AVAssetReaderTrackOutput(track: video, outputSettings: [kCVPixelBufferPixelFormatTypeKey as String: kCVPixelFormatType_420YpCbCr8BiPlanarVideoRange])
let aOut = AVAssetReaderTrackOutput(track: audio, outputSettings: [AVFormatIDKey: kAudioFormatLinearPCM, AVLinearPCMBitDepthKey: 16, AVLinearPCMIsFloatKey: false,
    AVLinearPCMIsBigEndianKey: false, AVLinearPCMIsNonInterleaved: false, AVSampleRateKey: 44100, AVNumberOfChannelsKey: 1])
reader.add(vOut); reader.add(aOut)

let writer = try AVAssetWriter(outputURL: dst, fileType: .mp4)
writer.shouldOptimizeForNetworkUse = true
let vIn = AVAssetWriterInput(mediaType: .video, outputSettings: [AVVideoCodecKey: AVVideoCodecType.h264, AVVideoWidthKey: w, AVVideoHeightKey: h,
    AVVideoScalingModeKey: AVVideoScalingModeResizeAspect,
    AVVideoCompressionPropertiesKey: [AVVideoAverageBitRateKey: kbps * 1000, AVVideoProfileLevelKey: AVVideoProfileLevelH264HighAutoLevel, AVVideoMaxKeyFrameIntervalDurationKey: 5]])
let aIn = AVAssetWriterInput(mediaType: .audio, outputSettings: [AVFormatIDKey: kAudioFormatMPEG4AAC, AVSampleRateKey: 44100, AVNumberOfChannelsKey: 1, AVEncoderBitRateKey: 64000])
writer.add(vIn); writer.add(aIn)
reader.startReading(); writer.startWriting(); writer.startSession(atSourceTime: .zero)

func pump(_ input: AVAssetWriterInput, _ out: AVAssetReaderTrackOutput, _ name: String, keep: @escaping (CMSampleBuffer) -> Bool) async {
    await withCheckedContinuation { (done: CheckedContinuation<Void, Never>) in
        input.requestMediaDataWhenReady(on: DispatchQueue(label: name)) {
            while input.isReadyForMoreMediaData {
                guard let s = out.copyNextSampleBuffer() else { input.markAsFinished(); done.resume(); return }
                if keep(s) { input.append(s) }
            }
        }
    }
}
nonisolated(unsafe) var next = 0.0
async let v: Void = pump(vIn, vOut, "video") { s in
    let t = CMSampleBufferGetPresentationTimeStamp(s).seconds
    if t + 0.002 < next { return false }
    next = max(next + 1.0 / 30, t); return true
}
async let s: Void = pump(aIn, aOut, "audio") { _ in true }
_ = await (v, s)
await writer.finishWriting()
print(writer.status == .completed ? "wrote \(a[2]) \(w)x\(h)" : "failed: \(String(describing: writer.error))")
