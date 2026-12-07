package ar.edu.unrc.gestion.materiales;

import org.flowable.engine.ProcessEngine;
import org.flowable.engine.ProcessEngineConfiguration;
import org.flowable.engine.impl.cfg.StandaloneProcessEngineConfiguration;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.Paths;
import java.util.HashMap;
import java.util.Map;

/**
 * Construye el ProcessEngine standalone conectado a la base Postgres de Flowable.
 */
public final class FlowableEngineFactory {

    private FlowableEngineFactory() {
    }

    public static ProcessEngine crearProcessEngine() {
        Map<String, String> env = cargarEnv();

        String host = obtenerConfig(env, "FLOWABLE_DB_HOST", "localhost");
        String port = obtenerConfig(env, "FLOWABLE_DB_PORT", "5433");
        String dbName = obtenerConfig(env, "POSTGRES_DB", "flowable");
        String user = obtenerConfig(env, "POSTGRES_USER", "flowable");
        String password = obtenerConfig(env, "POSTGRES_PASSWORD", "flowable");

        String jdbcUrl = String.format("jdbc:postgresql://%s:%s/%s", host, port, dbName);

        StandaloneProcessEngineConfiguration cfg = new StandaloneProcessEngineConfiguration();
        cfg.setJdbcUrl(jdbcUrl);
        cfg.setJdbcUsername(user);
        cfg.setJdbcPassword(password);
        cfg.setJdbcDriver("org.postgresql.Driver");
        cfg.setDatabaseSchemaUpdate(ProcessEngineConfiguration.DB_SCHEMA_UPDATE_FALSE);
        cfg.setAsyncExecutorActivate(false);

        return cfg.buildProcessEngine();
    }

    private static String obtenerConfig(Map<String, String> envFile, String key, String defaultValue) {
        String sys = System.getenv(key);
        if (sys != null && !sys.isBlank()) {
            return sys.trim();
        }
        String fromFile = envFile.get(key);
        if (fromFile != null && !fromFile.isBlank()) {
            return fromFile.trim();
        }
        return defaultValue;
    }

    private static Map<String, String> cargarEnv() {
        Map<String, String> result = new HashMap<>();
        Path[] candidates = new Path[] {
                Paths.get(".env"),
                Paths.get("..", ".env")
        };

        for (Path path : candidates) {
            if (Files.isRegularFile(path)) {
                try {
                    for (String line : Files.readAllLines(path, StandardCharsets.UTF_8)) {
                        String trimmed = line.trim();
                        if (trimmed.isEmpty() || trimmed.startsWith("#")) {
                            continue;
                        }
                        int idx = trimmed.indexOf('=');
                        if (idx > 0) {
                            String k = trimmed.substring(0, idx).trim();
                            String v = trimmed.substring(idx + 1).trim();
                            if ((v.startsWith("\"") && v.endsWith("\"")) || (v.startsWith("'") && v.endsWith("'"))) {
                                v = v.substring(1, v.length() - 1);
                            }
                            result.put(k, v);
                        }
                    }
                } catch (IOException ignored) {
                    // Si no se puede leer .env, se usan variables de entorno o valores por defecto.
                }
                break;
            }
        }
        return result;
    }
}
