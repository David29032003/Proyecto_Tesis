select texto_original, texto_reparado from {{ source('derivados', 'textos_reparados') }}
