package ai.ned.voice;

import android.app.Activity;
import android.os.Bundle;
import android.graphics.Typeface;
import android.view.ViewGroup;
import android.widget.ArrayAdapter;
import android.widget.Button;
import android.widget.EditText;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.Spinner;
import android.widget.TextView;

/** Honest first UI shell: generation stays disabled until a real Android engine is integrated. */
public final class MainActivity extends Activity {
    private int dp(float value) { return (int) (value * getResources().getDisplayMetrics().density + 0.5f); }
    private TextView label(String value, int size) {
        TextView v = new TextView(this); v.setText(value); v.setTextSize(size); v.setTextColor(0xFF18212F); return v;
    }
    private void space(LinearLayout root, int height) {
        TextView gap = new TextView(this); gap.setHeight(dp(height)); root.addView(gap);
    }
    @Override public void onCreate(Bundle state) {
        super.onCreate(state);
        getWindow().setStatusBarColor(0xFFF5F7FA);
        getWindow().setNavigationBarColor(0xFFF5F7FA);
        getWindow().getDecorView().setSystemUiVisibility(0x00002000 | 0x00000010);

        ScrollView scroll = new ScrollView(this);
        LinearLayout root = new LinearLayout(this); root.setOrientation(LinearLayout.VERTICAL);
        root.setPadding(dp(20), dp(28), dp(20), dp(28)); root.setBackgroundColor(0xFFF5F7FA);
        scroll.addView(root); setContentView(scroll);

        TextView title = label("NED Voice AI", 28); title.setTypeface(null, Typeface.BOLD); root.addView(title);
        TextView sub = label("Studio narasi pribadi · Android", 14); sub.setTextColor(0xFF64748B); root.addView(sub);
        space(root, 22);
        TextView status = label("MESIN SUARA BELUM TERPASANG", 13); status.setTypeface(null, Typeface.BOLD); status.setTextColor(0xFFB45309); root.addView(status);
        TextView detail = label("Kerangka aplikasi sudah dibuat. Inferensi offline dan kloning suara Indonesia belum tersedia; tombol generate dinonaktifkan agar tidak memberi kesan palsu.", 14); detail.setTextColor(0xFF475569); root.addView(detail);
        space(root, 22);

        TextView scriptLabel = label("Naskah narasi", 17); scriptLabel.setTypeface(null, Typeface.BOLD); root.addView(scriptLabel);
        EditText script = new EditText(this); script.setHint("Tulis atau tempel naskah di sini..."); script.setMinLines(5); script.setGravity(0x00800003 | 0x00000010);
        root.addView(script, new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT));
        space(root, 16);

        TextView styleLabel = label("Gaya penyampaian", 17); styleLabel.setTypeface(null, Typeface.BOLD); root.addView(styleLabel);
        Spinner style = new Spinner(this);
        String[] styles = {"Natural", "Storytelling", "Dokumenter", "Emosional", "Semangat", "Serius"};
        style.setAdapter(new ArrayAdapter<>(this, android.R.layout.simple_spinner_dropdown_item, styles)); root.addView(style);
        space(root, 18);

        Button generate = new Button(this); generate.setText("Generate suara — belum tersedia"); generate.setEnabled(false); root.addView(generate);
        space(root, 22);
        TextView queueTitle = label("Antrean audio", 17); queueTitle.setTypeface(null, Typeface.BOLD); root.addView(queueTitle);
        TextView queue = label("Belum ada audio. Setelah mesin lokal terintegrasi, antrean akan memproses satu per satu dan menyimpan hasil yang selesai.", 14); queue.setTextColor(0xFF64748B); root.addView(queue);
        space(root, 18);
        TextView privacy = label("Privasi: target penyimpanan suara referensi dan hasil berada di penyimpanan privat aplikasi. Belum ada rekaman yang dikirim atau disimpan oleh kerangka ini.", 12); privacy.setTextColor(0xFF64748B); root.addView(privacy);
    }
}
