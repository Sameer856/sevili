package care.sevili;

import android.Manifest;
import android.app.Activity;
import android.app.AlertDialog;
import android.content.pm.PackageManager;
import android.net.Uri;
import android.os.Bundle;
import android.view.View;
import android.webkit.*;
import android.widget.*;
import java.util.Arrays;

public class MainActivity extends Activity {
    private WebView web;
    private Uri origin;
    private PermissionRequest pending;
    private final int AUDIO = 7;
    @Override public void onCreate(Bundle state) { super.onCreate(state); showConnection(); }
    private boolean valid(Uri uri) {
        return uri != null && "https".equals(uri.getScheme()) && uri.getHost() != null && uri.getUserInfo() == null && uri.getQuery() == null && uri.getFragment() == null && (uri.getPath() == null || uri.getPath().isEmpty() || uri.getPath().equals("/"));
    }
    private void showConnection() {
        LinearLayout box = new LinearLayout(this); box.setOrientation(LinearLayout.VERTICAL); box.setPadding(32,48,32,32);
        TextView title = new TextView(this); title.setText(getString(getApplicationInfo().labelRes)); title.setTextSize(28); box.addView(title);
        TextView explanation = new TextView(this); explanation.setText("Connect to your Sevili care server using its trusted HTTPS address. Localhost on this phone is not your Mac. Sign in using the account for this app."); explanation.setTextSize(18); box.addView(explanation);
        EditText address = new EditText(this); address.setSingleLine(true); address.setInputType(android.text.InputType.TYPE_CLASS_TEXT | android.text.InputType.TYPE_TEXT_VARIATION_URI); address.setHint("https://care.example.com"); address.setText(getPreferences(MODE_PRIVATE).getString("server", "")); box.addView(address);
        CheckBox practice = new CheckBox(this); practice.setText("Practice mode (label reports Demo)"); practice.setChecked(getPreferences(MODE_PRIVATE).getBoolean("practice",false)); box.addView(practice);
        Button connect = new Button(this); connect.setText("Connect"); box.addView(connect);
        TextView error = new TextView(this); error.setTextSize(18); box.addView(error);
        connect.setOnClickListener(v -> { Uri uri = Uri.parse(address.getText().toString().trim()); if (!valid(uri)) {error.setText("Enter an HTTPS origin without a path, query, or credentials.");return;} getPreferences(MODE_PRIVATE).edit().putString("server",uri.toString()).putBoolean("practice",practice.isChecked()).apply(); origin = uri; openCare(); });
        setContentView(box);
    }
    private boolean sameOrigin(Uri uri) { return origin != null && "https".equals(uri.getScheme()) && origin.getHost().equals(uri.getHost()) && effectivePort(origin)==effectivePort(uri); }
    private int effectivePort(Uri uri) { return uri.getPort() == -1 ? 443 : uri.getPort(); }
    private void openCare() {
        LinearLayout layout = new LinearLayout(this); layout.setOrientation(LinearLayout.VERTICAL);
        Button settings = new Button(this); settings.setText("Server · " + BuildConfig.CARE_ROLE); settings.setOnClickListener(v -> { stopWeb();showConnection(); }); layout.addView(settings);
        web = new WebView(this); layout.addView(web, new LinearLayout.LayoutParams(-1,0,1)); setContentView(layout);
        WebSettings config = web.getSettings(); config.setJavaScriptEnabled(true); config.setDomStorageEnabled(true); config.setAllowFileAccess(false); config.setAllowContentAccess(false); config.setMixedContentMode(WebSettings.MIXED_CONTENT_NEVER_ALLOW); config.setMediaPlaybackRequiresUserGesture(false);
        CookieManager.getInstance().setAcceptThirdPartyCookies(web,false);
        web.setWebViewClient(new WebViewClient() {
            @Override public boolean shouldOverrideUrlLoading(WebView view, WebResourceRequest request) { return !sameOrigin(request.getUrl()); }
            @Override public void onReceivedError(WebView view, WebResourceRequest request, WebResourceError error) { if(request.isForMainFrame()) new AlertDialog.Builder(MainActivity.this).setTitle("Care server unavailable").setMessage("Check your connection and trusted HTTPS certificate. No care request was delivered from this screen.").setPositiveButton("Server",(d,w)->{stopWeb();showConnection();}).show(); }
            // Default WebView handling cancels invalid TLS certificates.
        });
        web.setWebChromeClient(new WebChromeClient() {
            @Override public void onPermissionRequest(PermissionRequest request) {
                runOnUiThread(() -> {
                    if (!sameOrigin(request.getOrigin()) || !Arrays.equals(request.getResources(), new String[]{PermissionRequest.RESOURCE_AUDIO_CAPTURE}) || BuildConfig.CARE_ROLE.equals("family")) { request.deny();return; }
                    if (pending != null) { request.deny(); return; }
                    pending = request;
                    new AlertDialog.Builder(MainActivity.this).setTitle("Allow microphone for Sevili?").setMessage("Audio will be sent to " + origin.getHost() + " only after consent in the care app.").setNegativeButton("Cancel",(d,w)->finishPermission(false)).setPositiveButton("Allow",(d,w)->{ if(checkSelfPermission(Manifest.permission.RECORD_AUDIO)==PackageManager.PERMISSION_GRANTED) finishPermission(true); else requestPermissions(new String[]{Manifest.permission.RECORD_AUDIO},AUDIO); }).setOnCancelListener(d->finishPermission(false)).show();
                });
            }
            @Override public void onPermissionRequestCanceled(PermissionRequest request) { if(pending==request) pending=null; }
        });
        Uri.Builder address = origin.buildUpon().path("/"+BuildConfig.CARE_ROLE+"/");
        if(getPreferences(MODE_PRIVATE).getBoolean("practice",false))address.appendQueryParameter("practice","1");
        web.loadUrl(address.build().toString());
    }
    private void finishPermission(boolean grant) { if(pending!=null) {if(grant) pending.grant(new String[]{PermissionRequest.RESOURCE_AUDIO_CAPTURE});else pending.deny();pending=null;} }
    @Override public void onRequestPermissionsResult(int code,String[] permissions,int[] results) {super.onRequestPermissionsResult(code,permissions,results);if(code==AUDIO)finishPermission(results.length>0&&results[0]==PackageManager.PERMISSION_GRANTED);}
    private void stopWeb() { finishPermission(false);if(web!=null){ web.loadUrl("about:blank");web.destroy();web=null;} }
    @Override protected void onPause() {super.onPause();if(web!=null) {web.onPause();CookieManager.getInstance().flush();}}
    @Override protected void onResume() {super.onResume();if(web!=null)web.onResume();}
    @Override protected void onDestroy() {stopWeb();super.onDestroy();}
    @Override public void onBackPressed() { if(web!=null&&web.canGoBack())web.goBack();else super.onBackPressed(); }
}
