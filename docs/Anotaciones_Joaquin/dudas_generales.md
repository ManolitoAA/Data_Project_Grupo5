# ❓ Dudas generales

## ¿Qué se asocia a "llegar a Irlanda"?

Se relaciona con tener datos, o al menos una noción, para cada **perfil / rol** de qué significa "llegar a Irlanda" o estar allá.

**¿Para qué?** Para poder, al momento de vender el producto, usar frases tipo Duolingo:

> *"Un 70 % de nuestros clientes de guardería está en Irlanda, listo, en 9 meses."*

🔑 Por eso es **clave** definir bien ese hito de "llegué a Irlanda".

## ¿Cómo guardamos los materiales en GCS? (#42)

Los PDF, vídeos e imágenes de cada tarea vivirán en **Google Cloud Storage (GCS)**. La BBDD solo guarda dónde está cada archivo (`material.ruta_gcs`). Falta decidir:

1. **Proyecto de GCP:** ¿cuál será y quién lo crea? Sin él no hay bucket.
2. **Origen de los archivos:** ¿Sonia los sube desde la app o ya los tiene en Drive o YouTube? Los vídeos pesan mucho: ¿van a GCS o se enlazan (p. ej. YouTube no listado)?
3. **Privacidad:** los materiales solo deberían verlos las profes de ese programa. ¿Bucket privado con enlaces temporales (URL firmadas)?
4. **Límites:** tamaño máximo y formatos admitidos por tipo (`video`, `pdf`, `imagen`).
5. **Mientras GCS no esté listo:** ¿guardamos un enlace en `ruta_gcs` o añadimos una columna `url`? Lo decidimos con la #13 (esquema).
6. **Coste:** cuánto cuesta en € el almacenamiento y la descarga (requisito del máster).
