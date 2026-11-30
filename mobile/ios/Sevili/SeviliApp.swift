import SwiftUI
import WebKit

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
        if practice { components?.queryItems = [URLQueryItem(name: "practice", value: "1")] }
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
                        Text("Enter the HTTPS address of your Sevili server. Sign in with the account for this app. Localhost on your phone is not your Mac.")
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
        configuration.allowsInlineMediaPlayback = true
        configuration.mediaTypesRequiringUserActionForPlayback = []
        let view = WKWebView(frame: .zero, configuration: configuration)
        view.navigationDelegate = context.coordinator
        view.uiDelegate = context.coordinator
        if #available(iOS 16.4, *) { view.isInspectable = false }
        view.load(URLRequest(url: url))
        return view
    }
    func updateUIView(_ uiView: WKWebView, context: Context) {}
    class Coordinator: NSObject, WKNavigationDelegate, WKUIDelegate {
        let origin: URL
        init(origin: URL) { self.origin = origin }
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
        func webView(_ webView: WKWebView, didFailProvisionalNavigation navigation: WKNavigation!, withError error: Error) {
            showError(webView)
        }
        private func showError(_ webView: WKWebView) {
            let html = "<meta name='viewport' content='width=device-width,initial-scale=1'><main style='font:20px system-ui;padding:28px'><h1>Unable to reach your care server</h1><p>Check your connection and the server’s trusted HTTPS certificate. Tap Server to change the address.</p><p>No care request has been delivered from this screen. For urgent help, contact someone nearby.</p></main>"
            webView.loadHTMLString(html, baseURL: origin)
        }
    }
}
