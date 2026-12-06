package ar.edu.unrc.gestion.flowable;

import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

public final class NotificadorBackendClient {
    private static final Logger LOGGER = LoggerFactory.getLogger(NotificadorBackendClient.class);
    private static final String DEFAULT_WEBHOOK_URL = "http://host.docker.internal:8000/webhooks/flowable";

    private static final HttpClient CLIENT = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(2))
            .build();

    private NotificadorBackendClient() {
    }

    public static void enviarEvento(
            String tipoOrigen,
            String processInstanceId,
            String actividadOTarea,
            String evento,
            String usuario,
            String timestamp) {

        String envUrl = System.getenv("BACKEND_WEBHOOK_URL");
        final String webhookUrl = (envUrl == null || envUrl.isBlank()) ? DEFAULT_WEBHOOK_URL : envUrl;

        String payload = String.format(
                "{\"tipo_origen\":\"%s\",\"process_instance_id\":\"%s\",\"actividad_o_tarea\":\"%s\",\"evento\":\"%s\",\"usuario\":\"%s\",\"timestamp\":\"%s\"}",
                escaparJson(tipoOrigen),
                escaparJson(processInstanceId),
                escaparJson(actividadOTarea),
                escaparJson(evento),
                escaparJson(usuario),
                escaparJson(timestamp)
        );

        try {
            HttpRequest request = HttpRequest.newBuilder()
                    .uri(URI.create(webhookUrl))
                    .timeout(Duration.ofSeconds(2))
                    .header("Content-Type", "application/json")
                    .POST(HttpRequest.BodyPublishers.ofString(payload))
                    .build();

            CLIENT.sendAsync(request, HttpResponse.BodyHandlers.discarding())
                    .thenAccept(resp -> LOGGER.info("[Gestion][Webhook] enviado={} status={} instancia={}",
                            evento, resp.statusCode(), processInstanceId))
                    .exceptionally(ex -> {
                        LOGGER.warn("[Gestion][Webhook] backend no disponible en {} ({}): {}",
                                webhookUrl, evento, ex.getMessage());
                        return null;
                    });
        } catch (Exception e) {
            LOGGER.warn("[Gestion][Webhook] error preparando request ({}): {}", evento, e.getMessage());
        }
    }

    private static String escaparJson(String valor) {
        if (valor == null) {
            return "";
        }
        return valor.replace("\\", "\\\\").replace("\"", "\\\"");
    }
}
