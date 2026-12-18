package kg;

import java.nio.file.Path;
import java.nio.file.Paths;

import dev.dirs.ProjectDirectories;

/**
 * Platform-correct cache / config / data directories for Gnomon tooling.
 *
 * Wraps {@link dev.dirs.ProjectDirectories} (Java port of the Rust
 * {@code directories} crate) so callers don't have to assemble their
 * own XDG / macOS / Windows paths.
 *
 * Layout per platform (with {@code qualifier="sh"}, {@code organization="Gnomon"},
 * {@code application="gnomon"}):
 *
 *   Linux:   $XDG_CACHE_HOME/gnomon           or $HOME/.cache/gnomon
 *            $XDG_CONFIG_HOME/gnomon          or $HOME/.config/gnomon
 *            $XDG_DATA_HOME/gnomon            or $HOME/.local/share/gnomon
 *   macOS:   $HOME/Library/Caches/sh.Gnomon.gnomon
 *            $HOME/Library/Application Support/sh.Gnomon.gnomon
 *   Windows: %LOCALAPPDATA%\Gnomon\gnomon\cache
 *            %APPDATA%\Gnomon\gnomon\config
 *            %LOCALAPPDATA%\Gnomon\gnomon\data
 *
 * Override via {@code GNOMON_CACHE_DIR} / {@code GNOMON_CONFIG_DIR} /
 * {@code GNOMON_DATA_DIR} env vars when CI or tests need a fixed path.
 */
public final class GnomonPaths {

    private static final ProjectDirectories DIRS =
        ProjectDirectories.from("sh", "Gnomon", "gnomon");

    private GnomonPaths() {}

    /** Author-local cache for transient artifacts (LLM responses,
     *  intermediate computations). Safe to delete. */
    public static Path cacheDir() {
        String env = System.getenv("GNOMON_CACHE_DIR");
        return env != null && !env.isEmpty()
            ? Paths.get(env)
            : Paths.get(DIRS.cacheDir);
    }

    /** Per-author configuration (API keys when stored locally,
     *  user preferences). Not safe to delete. */
    public static Path configDir() {
        String env = System.getenv("GNOMON_CONFIG_DIR");
        return env != null && !env.isEmpty()
            ? Paths.get(env)
            : Paths.get(DIRS.configDir);
    }

    /** Persistent author data not appropriate for cache or config
     *  (e.g., long-lived KG snapshots, fine-tune training corpora). */
    public static Path dataDir() {
        String env = System.getenv("GNOMON_DATA_DIR");
        return env != null && !env.isEmpty()
            ? Paths.get(env)
            : Paths.get(DIRS.dataDir);
    }
}
