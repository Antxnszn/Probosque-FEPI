# Matriz documental CC 2026

Referencias: Reglas de Operación de Capturando Carbono 2026, apartado 8.1.1.2, fracciones II–XI, en `scripts/documentos/CC/ROCapturandoCarbono2026.pdf`, páginas impresas 70–73; convocatoria en `scripts/documentos/CC/Convocatoria2026.pdf`. La columna de interfaz refleja `services/expediente-digital/app/requisitos_documentales.py`, no una validación jurídica de documentos.

| Requisito | Propietario | Poseedor | Otro | Sociedad | Núcleo agrario | Implementación local |
|---|---|---|---|---|---|---|
| Solicitud única y registro de información | Sí | Sí | Según calidad acreditada | Sí | Sí | FO-PB-501 y 502: código de generación al enviar; ejecución no verificada |
| Identificación y CURP de personas participantes | Sí | Sí | Sí | Sí | Presidencia, secretaría, tesorería y segunda persona | Identificación y CURP por persona; deduplicación por identidad |
| Comprobante de domicilio | Si identificación no contiene domicilio | Igual | Igual | Igual | Igual para participante aplicable | Condicional por participante |
| Propiedad o posesión | Documento acreditante | Documento acreditante | Según calidad acreditada | Documento acreditante o convenio aplicable | Carpeta básica o documento equivalente previsto | Un campo genérico de tenencia |
| Constitución y representación | Si representante | Si representante | Según calidad | Acta constitutiva y facultades | Acta de elección | Condicional sociedad/núcleo; carta poder condicional |
| Autorización de incorporación del predio | Según representación | Según representación | Según calidad | Según representación | Acta de asamblea correspondiente | Acta del predio para núcleo |
| Plano o croquis con coordenada | Sí | Sí | Según calidad | Sí | Sí | Se captura polígono; equivalencia documental no verificada |
| Registro de plantación | Solo plantación comercial maderable o navideña | Igual | Igual | Igual | Igual | Marcado como pendiente normativo y no obligatorio |
| Carta poder e identificaciones de participantes | Si se usa | Si se usa | Si se usa | Si se usa | No aparece opción en el formulario | Condicional para tipos no agrarios |

La regla de refrendo contempla simplificación cuando la documentación legal previa está vigente y no supera tres años. El backend consultado aplica una excepción documental específica a RHF, no a CC. Esto es una diferencia de implementación pendiente de revisión funcional y normativa; no demuestra por sí sola un incumplimiento en un caso concreto. La segunda persona beneficiaria de un núcleo agrario debe integrar el comisariado. Los archivos de prueba no acreditan identidad, propiedad ni representación y no deben usarse fuera de la instancia de pruebas.
