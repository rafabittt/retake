# Retake

**Revisão de vídeo quadro a quadro entre pessoas e agentes de IA.**

[English](README.md)

O cliente abre um link (pelo celular também), digita o nome, pausa o vídeo, toca no lugar ou desenha no quadro e escreve o que quer mudar. Sem conta, sem instalar nada.

A nota chega no seu computador como um arquivo simples (JSON), com a foto do quadro exato e o desenho. O agente que edita o vídeo (Claude Code ou outro) lê a nota, corrige, publica a versão nova e responde. O cliente vê a versão nova no mesmo link, compara com a anterior arrastando uma linha e aprova, ou diz que ainda está lá.

## O que ele faz

- **Um link por cliente ou projeto**, não por vídeo. Tudo que está na pasta do projeto aparece; arquivo novo aparece sozinho.
- **Versões pelo nome do arquivo.** `reel_v1.mp4` e `reel_v2.mp4` (ou `Reel v3.mov`) viram as versões 1 e 2 de "reel". A mais nova abre primeiro; a anterior fica a um toque, para comparar antes e depois.
- **Ponto, caneta, seta, caixa e círculo** no quadro, mais o trecho (início e fim). Avança quadro a quadro, câmera lenta, repetição, onda do áudio, atalhos de teclado.
- **Vida da nota:** aberta → corrigida (com a resposta do agente e em qual versão) → aprovada, ou "ainda está lá".
- **Feito para agentes:** as notas ficam em JSON ao lado do vídeo, com um `_readme` explicando cada campo. Tem também comando de terminal e servidor MCP.
- **Cópia leve:** vídeo grande ou que o navegador não toca (ProRes etc.) ganha uma cópia 720p só para a revisão, com o mesmo número de quadros por segundo. O original não é mexido.
- **Inglês e português**, claro e escuro, celular e computador.
- **Nada para instalar além do básico:** Python (já vem no Mac) e uma página HTML. `ffmpeg` para miniaturas e cópias leves; `cloudflared` para o link de fora.

## Como usar (Mac)

O jeito mais fácil é pedir ao Claude: *"cria um projeto no Retake com a pasta X e me dá o link do cliente"*.

Pelo terminal:

```bash
bin/retake new "Lançamento Acme" ~/Videos/acme
```

```bash
bin/retake start --share
```

```bash
bin/retake link lancamento-acme
```

O último comando mostra o link para mandar ao cliente. Na tela `http://localhost:8780/` você vê os projetos, liga e desliga o link de fora e copia os links.

Para testar sem vídeo de verdade: `scripts/make-demo.sh` e depois `bin/retake new "Demo" demo`.

## Para o agente

As notas ficam em `<pasta do projeto>/review/<vídeo>.json`, com a foto de cada quadro em `review/<vídeo>/note_<n>.jpg`. Comandos principais:

```bash
retake notes lancamento-acme                       # o que falta fazer
retake reply lancamento-acme reel 3 "Aumentei o logo em 30%" --fixed --as Claude
retake publish ~/renders/reel.mp4 --project lancamento-acme --video reel    # vira reel_v3.mp4
```

Servidor MCP para o Claude Code:

```bash
claude mcp add retake -- /caminho/para/retake/bin/retake mcp
```

O agente pode marcar como corrigida; só pessoa aprova.

## Onde roda

No seu computador. O link de fora é um túnel grátis da Cloudflare (sem conta). Dois avisos:

- **O computador precisa estar ligado** para o link abrir. Enquanto o túnel está ligado, o Mac não dorme sozinho (fechar a tampa ainda faz dormir). `retake service install` faz o Retake ligar sozinho quando você entra no Mac.
- **O endereço do túnel grátis muda** quando ele religa (por exemplo, depois de reiniciar o Mac). Aí é só copiar o link de novo na tela do Retake. Para um endereço fixo, rode seu próprio túnel (túnel fixo da Cloudflare com domínio, ou Tailscale Funnel) e coloque o endereço em `~/.retake/config.json`: `{"public_url": "https://revisao.seudominio.com"}`.

Uma versão na nuvem, sempre ligada, está nos planos.

## Segurança

- Cada link de projeto tem um código secreto longo. Quem tiver o link vê aquele projeto e escreve notas: trate como documento privado. `retake newlink <projeto>` troca o link (o antigo para de abrir).
- O convidado só vê os vídeos e notas daquele projeto e só apaga as notas dele. A lista de projetos, os ajustes e o resto do computador só abrem neste Mac.

## Licença

MIT © 2026 Marcai Tecnologia Ltda. Veja [LICENSE](LICENSE).
