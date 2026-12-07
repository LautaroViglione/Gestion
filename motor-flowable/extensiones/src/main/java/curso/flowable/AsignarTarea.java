package curso.flowable;

import java.util.List;
import org.flowable.engine.IdentityService;
import org.flowable.engine.TaskService;
import org.flowable.engine.delegate.TaskListener;
import org.flowable.engine.impl.cfg.ProcessEngineConfigurationImpl;
import org.flowable.engine.impl.util.CommandContextUtil;
import org.flowable.idm.api.User;
import org.flowable.task.service.delegate.DelegateTask;

public class AsignarTarea implements TaskListener {
    private static final long serialVersionUID = 1L;
    public static final String GRUPO_ADMIN = "administracion";

    @Override
    public void notify(DelegateTask task) {
        if (task.getAssignee() != null && !task.getAssignee().trim().isEmpty()) {
            return;
        }
        ProcessEngineConfigurationImpl config = CommandContextUtil.getProcessEngineConfiguration();
        IdentityService identityService = config.getIdentityService();
        TaskService taskService = config.getTaskService();

        List<User> admins = identityService.createUserQuery()
                .memberOfGroup(GRUPO_ADMIN)
                .orderByUserId().asc().list();

        String elegido = null;
        long menorCantidad = Long.MAX_VALUE;
        for (User u : admins) {
            long pendientes = taskService.createTaskQuery().taskAssignee(u.getId()).count();
            if (pendientes < menorCantidad) {
                menorCantidad = pendientes;
                elegido = u.getId();
            }
        }
        if (elegido != null) {
            taskService.setAssignee(task.getId(), elegido);
        }
    }
}
