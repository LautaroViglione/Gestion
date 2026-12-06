Algunas aclaraciones sobre lo que surgió en la clase de hoy:

Tareas y uso de la UI de Flowable: las tareas que no deban implementar mediante las aplicaciones se completan manualmente desde la interfaz de Flowable. También pueden utilizarla durante la presentación para mostrar el avance de las instancias de sus procesos.

Regla de negocio para evaluar la validez de una solicitud: se considera “curso en desarrollo” a toda instancia que ya haya pasado por la tarea “Habilitar acceso de la empresa” y que aún no haya finalizado. Las instancias que todavía no hayan pasado por esa tarea no se cuentan al evaluar la regla.

Por lo tanto, puede ocurrir que en algún momento se estén dictando más de cinco cursos simultáneamente. Esto es válido: la regla se verifica al evaluar cada solicitud, considerando las instancias que cumplen el criterio anterior en ese momento.
Buenas, les comparto un ejemplo ejecutable en Flowable (usé el editor de flowable para crearlo) para que adapten la compensación de recursos en el subproceso Preparar curso del proyecto.

 ---

Buenas, les comparto un ejemplo ejecutable en Flowable (usé el editor de flowable para crearlo) para que adapten la compensación de recursos en el subproceso Preparar curso del proyecto.

Al revisar el ejemplo, fíjense en dos cosas:


Cómo se dispara cada compensación. Dentro del subproceso de evento Cancelar hay dos eventos intermedios de lanzamiento de compensación. En la propiedad Compensation activity reference de cada evento se indica el ID de la actividad que se quiere compensar (reservar1 o reservar2). Revisen también el evento de compensación ligado al borde de cada reserva y su asociación con la tarea que libera el recurso. En el proyecto, usen los IDs de sus propias actividades y agreguen un disparador por cada actividad que corresponda compensar.
Cómo se distingue la salida normal de la cancelación. El ejemplo inicializa la variable de proceso pasajeCancelado en false antes de entrar a Reservar de Pasaje. Después de ejecutar las compensaciones, el subproceso de evento cambia su valor a true. La compuerta exclusiva que está fuera de Reservar de Pasaje consulta esa variable y deriva el flujo a Cerrar si hubo cancelación o a Archivar por la salida por defecto. Adapten esa decisión a las salidas de Preparar curso.


Para inicializar y actualizar la variable pueden usar dos tareas de script, como en el ejemplo, o execution listeners. Si usan listeners, inicialicen la variable al entrar a Preparar curso y cámbienla a true al finalizar la rama de cancelación, una vez completadas las compensaciones. En ambos casos, guárdenla como variable de proceso para que la compuerta pueda leerla al salir del subproceso.

El temporizador que inicia el subproceso de evento Cancelar está configurado en 10 segundos para facilitar las pruebas. Pueden aumentar ese tiempo si necesitan completar una o ambas reservas antes de que se dispare. Para probar la salida normal, completen también las dos verificaciones antes de que venza el temporizador. Para probar la cancelación, dejen alguna verificación pendiente y esperen a que se dispare.

Para la prueba, dejen a propósito una tarea de usuario dentro del subproceso de evento, justo después de los disparadores de compensación. Esa tarea sirve como punto de pausa para observar el orden de ejecución. Flowable les permite completarla recién cuando hayan terminado todas las tareas de compensación que se activaron. Verifiquen que se liberen los recursos cuya reserva se completó y que, al completar la tarea de prueba, el proceso continúe por la salida de cancelación.

ver: seg_ejemplo_con_compensacion.bpmn20.xml

---

Sobre la presentación. No deben hacer slides, deben mostrar que las app funcionan como se pide (al código lo veré antes) . Dividanse en como mostrar las funcionalidades. Tengan en cuenta que deberían ejecutar distintas instancias para cubrir los distintos caminos del modelo. Traigan ejecutadas (antes de la presentación) muchas instancias del proceso para que los puntos de la sección 4.3 y 4.4 tengan sentido.

---

Buenas, ante varias consultas sobre las asociaciones de compensación en Flowable Modeler 6.8.0, les aclaro que existe un problema de visualización cuando se utilizan Pools. En algunos casos, el Modeler muestra incorrectamente las asociaciones de compensación, pero esto no significa que se hayan convertido en flujos de secuencia (sequenceFlow) ni que el proceso funcione incorrectamente. He realizado pruebas publicando y ejecutando procesos con compensaciones, y estas funcionan correctamente.

Por otro lado, les recomiendo que en sus proyectos hagan lo mismo que en el ejemplo de compensación que les pasé: dejen a propósito una tarea de usuario dentro del subproceso de evento, justo después de los disparadores de compensación. En el ejemplo, esta tarea se llama “Dejar una actividad User para que pare”. Su objetivo es introducir un punto de pausa que permita observar el orden de ejecución. Flowable les permitirá completarla recién cuando hayan finalizado todas las tareas de compensación que se activaron. Verifiquen que se liberen correctamente los recursos cuyas reservas se habían completado y que, una vez finalizadas las compensaciones y completada esta tarea de usuario, el proceso continúe por la salida de cancelación correspondiente.
Respecto a esta frase:“…el proceso continúe por la salida de cancelación correspondiente.” en el ejemplo que les pase esta implementado con una compuerta XOR. Imiten esta forma en sus proyectos.

---

Buenas. Para la presentación, les pido que tengan todos los escenarios preparados para poder mostrarlos de la manera más ágil posible. Por ejemplo, para demostrar el funcionamiento de la regla de negocio, pueden tener previamente cinco instancias en ejecución. Lo mismo se aplica a los demás escenarios: preparen las condiciones necesarias para evitar demoras durante la presentación.
