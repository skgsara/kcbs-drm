// Prints java.util.Random reference outputs from the installed JDK (independent reference implementation).
// Usage: java JavaRandomKat SEED...   one line per seed: nextInt x8 | nextBytes(16) | nextLong x2 | nextInt(256) x16 | continuous next(32) after setSeed
import java.util.Random;
public class JavaRandomKat {
    public static void main(String[] a) {
        for (String s : a) {
            long seed = Long.parseLong(s);
            StringBuilder sb = new StringBuilder("seed " + seed + " nextInt");
            Random r = new Random(seed);
            for (int i = 0; i < 8; i++) sb.append(' ').append(Integer.toUnsignedString(r.nextInt()));
            r = new Random(seed); byte[] b = new byte[16]; r.nextBytes(b);
            sb.append(" nextBytes ");
            for (byte x : b) sb.append(String.format("%02x", x & 0xff));
            r = new Random(seed); sb.append(" nextLong ").append(Long.toUnsignedString(r.nextLong())).append(' ').append(Long.toUnsignedString(r.nextLong()));
            r = new Random(seed); sb.append(" nextInt256");
            for (int i = 0; i < 16; i++) sb.append(' ').append(r.nextInt(256));
            r = new Random(seed); sb.append(" nextDouble256");
            for (int i = 0; i < 4; i++) sb.append(' ').append((int) (r.nextDouble() * 256));
            System.out.println(sb);
        }
    }
}
