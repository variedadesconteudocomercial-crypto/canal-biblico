# canal-biblico

Shorts com versículo + reflexão, gerados e publicados pelo GitHub Actions (tudo gratuito).

- **Versículos:** vêm da planilha do Google (`PLANILHA_ID`). O texto bíblico sai sempre do arquivo da
  Bíblia (Bíblia Livre, World English Bible, Reina-Valera 1909); a IA (Gemini) escreve só a reflexão.
- **Narração:** Edge-TTS. **Fundo:** vídeos do Pixabay (sem chave, degradê).
- **Envio:** YouTube como **privado** (`vars.PRIVACIDADE`), para aprovação manual.

## Planilha

Colunas usadas: `ordem`, `ref` (código USFX, ex.: `PSA 23:1` ou `PRO 3:5-6`), `tema`, `categoria`,
`status`. Linhas com `status` vazio ou `pendente` entram na fila, na ordem da coluna `ordem`;
qualquer outro valor (ex.: `pular`) tira a linha. O que já foi publicado fica em `estado/<canal>.json`.

A planilha precisa estar compartilhada como **Qualquer pessoa com o link: Leitor**.
Para trocar de planilha, crie a variável `PLANILHA_ID` (e `PLANILHA_ABA`, o gid, se não for a primeira aba).

## Execução

- **Actions → publicar-biblia → Run workflow**: `testar` (gera o vídeo e guarda nos artefatos),
  `publicar` ou `validar` (confere se todas as referências da planilha existem nas três Bíblias).
- **Horários automáticos:** cron-job.org chama
  `POST https://api.github.com/repos/<dono>/canal-biblico/actions/workflows/publicar.yml/dispatches`
  com `{"ref":"main","inputs":{"canal":"pt","modo":"publicar"}}` (o agendamento do GitHub atrasa e pula).

## Segredos (Settings → Secrets and variables → Actions)

`GEMINI_API_KEY`, `PIXABAY_KEY`, `YT_PT_CLIENT_ID`, `YT_PT_CLIENT_SECRET`, `YT_PT_REFRESH_TOKEN`
(o refresh token define em qual canal o vídeo é publicado).
