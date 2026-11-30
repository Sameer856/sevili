import SwiftUI
import WebKit
import AVFoundation

@main
struct SeviliApp: App {
    var body: some Scene { WindowGroup { CareRoot() } }
}

struct CareRoot: View {
    @AppStorage("careServer") private var server = ""
    @AppStorage("practiceMode") private var practice = false
    @State private var draft = ""
    @State private var editing = false
    private var role: String { Bundle.main.object(forInfoDictionaryKey: "SeviliRole") as? String ?? "elderly" }
    private var validURL: URL? {
        guard let url = URL(string: server), url.scheme == "https", url.host != nil,
              url.user == nil, url.password == nil, url.query == nil, url.fragment == nil,
              url.path == "" || url.path == "/" else { return nil }
        var components = URLComponents(url: url.appendingPathComponent(role).appendingPathComponent(""), resolvingAgainstBaseURL: false)
        var queryItems = [URLQueryItem(name: "native_shell", value: "2")]
        if practice { queryItems.append(URLQueryItem(name: "practice", value: "1")) }
        components?.queryItems = queryItems
        return components?.url
    }
    var body: some View {
        VStack(spacing: 0) {
            HStack { Text("Sevili · \(role.capitalized)").font(.headline); Spacer(); Button("Server") { draft = server; editing = true } }.padding()
            if let url = validURL, !editing {
                CareWebView(url: url).id(server + String(practice))
            } else {
                Form {
                    Section("Connect to your care circle") {
                        Text("Enter the HTTPS address of your Sevili server. This demo has no authentication or password. Localhost on your phone is not your Mac.")
                        TextField("https://care.example.com", text: $draft).textContentType(.URL).keyboardType(.URL).textInputAutocapitalization(.never).autocorrectionDisabled()
                        Toggle("Practice mode (label reports Demo)", isOn: $practice)
                        Button("Connect") {
                            let candidate = draft.trimmingCharacters(in: .whitespacesAndNewlines)
                            guard let url = URL(string: candidate), url.scheme == "https", url.host != nil,
                                  url.user == nil, url.password == nil, url.query == nil, url.fragment == nil,
                                  url.path == "" || url.path == "/" else { return }
                            server = candidate; editing = false
                        }
                        Text("The server needs a certificate trusted by this iPhone. This app does not bypass certificate warnings. Audio processing requires consent in the care app and iOS microphone permission.").font(.footnote)
                    }
                    if validURL != nil { Button("Cancel") { editing = false } }
                }
            }
        }
    }
}

struct CareWebView: UIViewRepresentable {
    let url: URL
    func makeCoordinator() -> Coordinator { Coordinator(origin: url) }
    func makeUIView(context: Context) -> WKWebView {
        let configuration = WKWebViewConfiguration()
        configuration.userContentController.addScriptMessageHandler(context.coordinator, contentWorld: .page, name: "seviliSpeech")
        print("Sevili speech handler installed")
        configuration.allowsInlineMediaPlayback = true
        configuration.mediaTypesRequiringUserActionForPlayback = []
        let view = WKWebView(frame: .zero, configuration: configuration)
        view.navigationDelegate = context.coordinator
        view.uiDelegate = context.coordinator
        if #available(iOS 16.4, *) { view.isInspectable = false }
        // The native shell loads current app code. Preserve cookies, settings and the text outbox.
        let coordinator = context.coordinator
        configuration.websiteDataStore.removeData(ofTypes: [WKWebsiteDataTypeServiceWorkerRegistrations, WKWebsiteDataTypeFetchCache, WKWebsiteDataTypeDiskCache, WKWebsiteDataTypeMemoryCache], modifiedSince: .distantPast) {
            guard !coordinator.disposed else { return }
            view.load(URLRequest(url: self.url, cachePolicy: .reloadIgnoringLocalCacheData))
        }
        return view
    }
    func updateUIView(_ uiView: WKWebView, context: Context) {}
    static func dismantleUIView(_ view: WKWebView, coordinator: Coordinator) {
        view.configuration.userContentController.removeScriptMessageHandler(forName: "seviliSpeech", contentWorld: .page)
        coordinator.disposed = true
        view.stopLoading()
        coordinator.stopSpeech()
    }
    class Coordinator: NSObject, WKNavigationDelegate, WKUIDelegate, WKScriptMessageHandlerWithReply, AVSpeechSynthesizerDelegate {
        let origin: URL
        var disposed = false
        private let synthesizer = AVSpeechSynthesizer()
        private var backgroundObserver: NSObjectProtocol?
        init(origin: URL) {
            self.origin = origin
            super.init()
            synthesizer.delegate = self
            backgroundObserver = NotificationCenter.default.addObserver(forName: UIApplication.didEnterBackgroundNotification, object: nil, queue: .main) { [weak self] _ in self?.stopSpeech() }
        }
        deinit { if let observer = backgroundObserver { NotificationCenter.default.removeObserver(observer) } }
        func stopSpeech() {
            synthesizer.stopSpeaking(at: .immediate)
            try? AVAudioSession.sharedInstance().setActive(false, options: .notifyOthersOnDeactivation)
        }
        func userContentController(_ userContentController: WKUserContentController, didReceive message: WKScriptMessage, replyHandler: @escaping (Any?, String?) -> Void) {
            print("Sevili native speech request received")
            let source = message.frameInfo.securityOrigin
            guard message.frameInfo.isMainFrame, source.protocol == "https", source.host == origin.host,
                  source.port == (origin.port ?? 443) || (origin.port == nil && source.port == 0),
                  let body = message.body as? [String: Any], let action = body["action"] as? String else {
                replyHandler(nil, "Untrusted speech request."); return
            }
            if action == "cancel" { stopSpeech(); replyHandler(["cancelled": true], nil); return }
            guard action == "speak", let text = body["text"] as? String, !text.isEmpty, text.count <= 4000,
                  let language = body["language"] as? String, ["en", "ta", "hi"].contains(language),
                  let voice = AVSpeechSynthesisVoice.speechVoices().first(where: { $0.language.hasPrefix(language) && $0.identifier.hasPrefix("com.apple.") }) else {
                replyHandler(nil, "Install a local system voice for this language."); return
            }
            stopSpeech()
            do {
                try AVAudioSession.sharedInstance().setCategory(.playback, mode: .spokenAudio, options: .duckOthers)
                try AVAudioSession.sharedInstance().setActive(true)
                let utterance = AVSpeechUtterance(string: text)
                utterance.voice = voice
                utterance.rate = AVSpeechUtteranceDefaultSpeechRate * 0.9
                synthesizer.speak(utterance)
                replyHandler(["accepted": true], nil)
            } catch { replyHandler(nil, "Spoken audio is unavailable.") }
        }
        func speechSynthesizer(_ synthesizer: AVSpeechSynthesizer, didStart utterance: AVSpeechUtterance) {
            print("Sevili native speech: started")
        }
        func speechSynthesizer(_ synthesizer: AVSpeechSynthesizer, didFinish utterance: AVSpeechUtterance) {
            if !synthesizer.isSpeaking { try? AVAudioSession.sharedInstance().setActive(false, options: .notifyOthersOnDeactivation) }
        }
        func webView(_ webView: WKWebView, decidePolicyFor navigationAction: WKNavigationAction, decisionHandler: @escaping (WKNavigationActionPolicy) -> Void) {
            guard let target = navigationAction.request.url,
                  target.scheme == origin.scheme, target.host == origin.host, target.port == origin.port,
                  navigationAction.targetFrame?.isMainFrame != false else { decisionHandler(.cancel); return }
            decisionHandler(.allow)
        }
        func webView(_ webView: WKWebView, requestMediaCapturePermissionFor securityOrigin: WKSecurityOrigin, initiatedByFrame frame: WKFrameInfo, type: WKMediaCaptureType, decisionHandler: @escaping (WKPermissionDecision) -> Void) {
            // WebKit prompts the user. Never automatically grant or grant camera access.
            guard type == .microphone, securityOrigin.protocol == "https", securityOrigin.host == origin.host,
                  (securityOrigin.port == (origin.port ?? 443) || (origin.port == nil && securityOrigin.port == 0)), frame.isMainFrame else { decisionHandler(.deny); return }
            decisionHandler(.prompt)
        }
        func webView(_ webView: WKWebView, didFinish navigation: WKNavigation!) {
            webView.evaluateJavaScript("typeof window.webkit?.messageHandlers?.seviliSpeech?.postMessage") { value, error in
                print("Sevili speech bridge available:", (value as? String) == "function")
            }
        }
        func webView(_ webView: WKWebView, didFailProvisionalNavigation navigation: WKNavigation!, withError error: Error) {
            showError(webView)
        }
        private func showError(_ webView: WKWebView) {
            let html = "<meta name='viewport' content='width=device-width,initial-scale=1'><main style='font:20px system-ui;padding:28px'><h1>Unable to reach your care server</h1><p>Check your connection and the server’s trusted HTTPS certificate. Tap Server to change the address.</p><p>No care request has been delivered from this screen. For urgent help, contact someone nearby.</p></main>"
            webView.loadHTMLString(html, baseURL: origin)
        }
    }
}
