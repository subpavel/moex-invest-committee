package io.github.subpavel.moexcommittee;

import java.net.URI;
import java.net.URISyntaxException;
import java.util.Locale;

/** URI policy shared by all WebView navigation/resource checks. */
final class OriginPolicy {
    static final String DEFAULT = "http://127.0.0.1:8765";
    private final String scheme;
    private final String host;
    private final int port;
    private final String origin;
    private OriginPolicy(String scheme, String host, int port) {
        this.scheme = scheme;
        this.host = host;
        this.port = port;
        int defaultPort = scheme.equals("https") ? 443 : 80;
        this.origin = scheme + "://" + host + (port == defaultPort ? "" : ":" + port);
    }
    static OriginPolicy parse(String input) {
        URI uri = uri(input == null ? "" : input.trim());
        String host = normalizedHost(uri);
        String scheme = lower(uri.getScheme());
        int port = effectivePort(uri, scheme);
        if (!scheme.equals("http") && !scheme.equals("https"))
            throw new IllegalArgumentException("Разрешены только HTTP и HTTPS.");
        if (scheme.equals("http") && !host.equals("127.0.0.1") && !host.equals("localhost"))
            throw new IllegalArgumentException("HTTP разрешён только на этом устройстве.");
        String path = uri.getRawPath();
        if (uri.getRawQuery() != null || uri.getRawFragment() != null ||
                (path != null && !path.isEmpty() && !path.equals("/")))
            throw new IllegalArgumentException("Введите только адрес сервера и порт.");
        return new OriginPolicy(scheme, host, port);
    }
    boolean allows(String input) {
        try {
            URI uri = uri(input);
            String candidateScheme = lower(uri.getScheme());
            return scheme.equals(candidateScheme)
                    && host.equals(normalizedHost(uri)) && port == effectivePort(uri, candidateScheme);
        } catch (IllegalArgumentException ex) { return false; }
    }
    String root() { return origin + "/"; }
    private static URI uri(String input) {
        if (input == null || input.indexOf('\\') >= 0)
            throw new IllegalArgumentException("Некорректный адрес сервера.");
        try {
            URI uri = new URI(input);
            if (!uri.isAbsolute() || uri.isOpaque() || uri.getRawUserInfo() != null)
                throw new IllegalArgumentException("Некорректный адрес сервера.");
            return uri;
        } catch (URISyntaxException ex) { throw new IllegalArgumentException("Некорректный адрес сервера."); }
    }
    private static String normalizedHost(URI uri) {
        String host = lower(uri.getHost());
        if (host.isEmpty() || host.endsWith(".") || host.contains("%")
                || !host.matches("[a-z0-9.\\-]+|\\[[a-f0-9:.]+\\]"))
            throw new IllegalArgumentException("Некорректное имя сервера.");
        return host;
    }
    private static int effectivePort(URI uri, String scheme) {
        int port = uri.getPort();
        if (port == -1) return scheme.equals("https") ? 443 : 80;
        if (port < 1 || port > 65535) throw new IllegalArgumentException("Некорректный порт.");
        return port;
    }
    private static String lower(String input) { return input == null ? "" : input.toLowerCase(Locale.ROOT); }
}
