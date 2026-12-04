import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.KeyFactory;
import java.security.MessageDigest;
import java.security.Signature;
import java.security.spec.X509EncodedKeySpec;
import java.util.Base64;
import java.util.HexFormat;
import java.util.Set;
import java.util.TreeMap;
import java.util.regex.Matcher;
import java.util.regex.Pattern;
import java.util.zip.ZipEntry;
import java.util.zip.ZipInputStream;

public class ToolVerify {
    static final String KEY_ID = "tools-2026-12";
    static final String PUBLIC_KEY = "MCowBQYDK2VwAyEASw7UWbXUrSPk9uK6fL2A/O+ENZLjbQ+ZRlFf0jXPOz8=";
    static final Pattern WASM = Pattern.compile("[A-Za-z0-9_-][A-Za-z0-9._-]{0,58}\\.wasm");
    static final Set<String> FIXED = Set.of("tool.json", "main.js", "logo.svg", "README.md", "LICENSE", "LICENSE.txt", "signature.json");

    public static void main(String[] a) throws Exception {
        if (a.length != 2 || !a[0].equals("verify")) {
            System.err.println("usage: ToolVerify.java verify <tool.amtool>");
            System.exit(2);
        }
        System.exit(verify(Path.of(a[1])) ? 0 : 1);
    }

    static String listing(TreeMap<String, byte[]> files) throws Exception {
        StringBuilder text = new StringBuilder("AbsentMotion tool v2\n");
        for (var e : files.entrySet()) {
            if (e.getKey().equals("signature.json")) continue;
            text.append(e.getKey()).append('\t').append(e.getValue().length).append('\t')
                .append(HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256").digest(e.getValue()))).append('\n');
        }
        return text.toString();
    }

    static boolean verify(Path amtool) throws Exception {
        TreeMap<String, byte[]> files = new TreeMap<>();
        try (ZipInputStream zip = new ZipInputStream(Files.newInputStream(amtool))) {
            for (ZipEntry e; (e = zip.getNextEntry()) != null; ) {
                if (e.isDirectory() || !(FIXED.contains(e.getName()) || WASM.matcher(e.getName()).matches()) || files.put(e.getName(), zip.readAllBytes()) != null) {
                    System.out.println("not a tool package: " + e.getName());
                    return false;
                }
            }
        }
        byte[] raw = files.get("signature.json");
        if (raw == null) {
            System.out.println("not signed");
            return false;
        }
        String json = new String(raw, StandardCharsets.UTF_8);
        Matcher key = Pattern.compile("\"key\"\\s*:\\s*\"([^\"]*)\"").matcher(json);
        Matcher sig = Pattern.compile("\"signature\"\\s*:\\s*\"([A-Za-z0-9+/=]*)\"").matcher(json);
        if (!key.find() || !sig.find() || !key.group(1).equals(KEY_ID)) {
            System.out.println("not signed by AbsentMotion");
            return false;
        }
        Signature verifier = Signature.getInstance("Ed25519");
        verifier.initVerify(KeyFactory.getInstance("Ed25519").generatePublic(new X509EncodedKeySpec(Base64.getDecoder().decode(PUBLIC_KEY))));
        verifier.update(listing(files).getBytes(StandardCharsets.UTF_8));
        boolean ok = verifier.verify(Base64.getDecoder().decode(sig.group(1)));
        System.out.println(ok ? "signed by AbsentMotion" : "not signed by AbsentMotion");
        return ok;
    }
}
