package io.github.subpavel.moexcommittee;
public final class OriginPolicyTest {
    private static int checks;
    public static void main(String[] args) {
        OriginPolicy local = OriginPolicy.parse(" HTTP://127.0.0.1:8765/ ");
        equal(local.root(), "http://127.0.0.1:8765/");
        yes(local.allows("http://127.0.0.1:8765/api/evaluate"));
        yes(local.allows("http://127.0.0.1:8765/api/config?q=x"));
        no(local.allows("http://127.0.0.1:8766/"));
        no(local.allows("http://localhost:8765/"));
        no(local.allows("https://127.0.0.1:8765/"));
        no(local.allows("http://127.0.0.1.evil.example:8765/"));
        no(local.allows("http://127.0.0.1:8765@evil.example/"));
        no(local.allows("http://user@127.0.0.1:8765/"));
        no(local.allows("http://127.0.0.1:8765\\@evil.example/"));
        no(local.allows("file:///data/local.txt"));
        no(local.allows("content://private/file"));
        no(local.allows("javascript:alert(1)"));
        no(local.allows("data:text/html,test"));
        no(local.allows("intent://x"));
        no(local.allows("https://evil.example/"));
        no(local.allows(null));
        OriginPolicy tls = OriginPolicy.parse("https://committee.example:443/");
        equal(tls.root(), "https://committee.example/");
        yes(tls.allows("https://COMMITTEE.EXAMPLE/api/config"));
        yes(tls.allows("https://committee.example:443/api/evaluate"));
        no(tls.allows("https://committee.example:444/api/evaluate"));
        no(tls.allows("https://committee.example.evil.example/"));
        no(tls.allows("http://committee.example/"));
        equal(OriginPolicy.parse("http://localhost:8765").root(), "http://localhost:8765/");
        equal(OriginPolicy.parse("https://192.168.10.2:8443").root(), "https://192.168.10.2:8443/");
        rejected("http://192.168.1.1:8765");
        rejected("http://evil.example");
        rejected("http://127.0.0.1.evil.example");
        rejected("https://user:password@host.example");
        rejected("https://host.example/path");
        rejected("https://host.example/?token=private");
        rejected("https://host.example/#token");
        rejected("https://host.example:0");
        rejected("https://host.example:65536");
        rejected("https://host.example.");
        rejected("ftp://localhost");
        rejected("localhost:8765");
        rejected("http://127.0.0.1:8765\\@evil.example");
        System.out.println("OriginPolicy: " + checks + " checks passed");
    }
    private static void yes(boolean value) {
        checks++;
        if (!value) throw new AssertionError("Expected true at check " + checks);
    }
    private static void no(boolean value) { yes(!value); }
    private static void equal(String got, String expected) {
        checks++;
        if (!got.equals(expected)) throw new AssertionError(got + " != " + expected);
    }
    private static void rejected(String address) {
        checks++;
        try { OriginPolicy.parse(address); } catch (IllegalArgumentException expected) { return; }
        throw new AssertionError("Accepted " + address);
    }
}
