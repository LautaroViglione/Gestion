package curso.flowable;

import java.sql.Connection;
import java.sql.DriverManager;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import org.flowable.engine.delegate.DelegateExecution;
import org.flowable.engine.delegate.JavaDelegate;

public class HabilitarAccesoEmpresaDelegate implements JavaDelegate {
    @Override
    public void execute(DelegateExecution execution) {
        String instanceId = execution.getProcessInstanceId();
        String url = System.getenv("INSTITUCION_DB_URL");
        if (url == null || url.isBlank()) url = "jdbc:postgresql://postgres:5432/institucion";
        String user = System.getenv("POSTGRES_USER");
        if (user == null || user.isBlank()) user = "flowable";
        String pass = System.getenv("POSTGRES_PASSWORD");
        if (pass == null || pass.isBlank()) pass = "flowable";

        try (Connection conn = DriverManager.getConnection(url, user, pass);
             PreparedStatement q = conn.prepareStatement(
                     "SELECT e.id, e.usuario FROM cursos c JOIN empresas e ON c.empresa_id = e.id WHERE c.process_instance_id = ?")) {
            q.setString(1, instanceId);
            try (ResultSet rs = q.executeQuery()) {
                if (rs.next()) {
                    int empresaId = rs.getInt("id");
                    String usuarioActual = rs.getString("usuario");
                    String usuarioFinal = (usuarioActual != null && !usuarioActual.isBlank())
                            ? usuarioActual : ("emp_" + empresaId);
                    try (PreparedStatement upd = conn.prepareStatement(
                            "UPDATE empresas SET usuario = COALESCE(usuario, ?), clave_hash = COALESCE(clave_hash, '1234') WHERE id = ?")) {
                        upd.setString(1, usuarioFinal);
                        upd.setInt(2, empresaId);
                        upd.executeUpdate();
                    }
                    execution.setVariable("usuarioEmpresa", usuarioFinal);
                }
            }
        } catch (Exception e) {
            System.err.println("Error habilitando cuenta de empresa: " + e.getMessage());
        }
    }
}
