# Retake

**Ferramenta grátis e de código aberto para revisar vídeo com o cliente. Ele marca o quadro exato, você ou o seu agente de IA corrige.**

Site: https://rafabitt.com.br/retake/pt/

[English](README.md)

<p align="center">
  <img src="docs/review-desktop.png" alt="Página de revisão do Retake: nota marcada no quadro, com a resposta do agente e Aprovar / Ainda está lá" width="74%">
  <img src="docs/review-mobile.png" alt="Celular, modo escuro" width="22%">
</p>

O cliente abre um link (pelo celular também), pausa o vídeo, toca no lugar ou desenha no quadro e escreve o que quer mudar. Só digita o nome ao enviar a primeira nota. Sem conta, sem instalar nada.

A nota chega no seu computador como um arquivo simples (JSON), com a foto do quadro exato e o desenho. O agente que edita o vídeo (Claude Code ou outro) lê a nota, corrige, publica a versão nova e responde. O cliente vê a versão nova no mesmo link, compara com a anterior arrastando uma linha e aprova, ou diz que ainda está lá.

## É uma alternativa ao Frame.io?

Para receber comentários e aprovações do cliente, sim: comentário e desenho no quadro exato, comparação de versões e aprovação de cada correção, grátis. Não é um serviço na nuvem: não tem armazenamento online nem contas de equipe, e o seu computador precisa estar ligado para o link abrir. O Retake não tem ligação com o Frame.io nem com a Adobe.

## O que ele faz

- **Um link por cliente ou projeto**, não por vídeo. Tudo que está na pasta do projeto aparece; arquivo novo aparece sozinho.
- **Versões pelo nome do arquivo.** `reel_v1.mp4` e `reel_v2.mp4` (ou `Reel v3.mov`) viram as versões 1 e 2 de "reel". A mais nova abre primeiro; a anterior fica a um toque, para comparar antes e depois.
- **Ponto, caneta, seta, caixa e círculo** no quadro, mais o trecho (início e fim). Avança quadro a quadro, câmera lenta, repetição, onda do áudio, atalhos de teclado.
- **Vida da nota:** aberta → corrigida (com a resposta do agente e em qual versão) → aprovada, ou "ainda está lá".
- **Feito para agentes:** as notas ficam em JSON ao lado do vídeo, com um `_readme` explicando cada campo. Tem também comando de terminal e servidor MCP.
- **Cópia leve:** vídeo grande ou que o navegador não toca (ProRes etc.) ganha uma cópia 720p só para a revisão, com o mesmo número de quadros por segundo. O original não é mexido.
- **Inglês e português**, claro e escuro, celular e computador.
- **Leve de instalar:** Python 3.9 ou mais novo e uma página HTML, nada mais do pip. `ffmpeg` para miniaturas e cópias leves; `cloudflared` para o link de fora.

![Comparando duas versões com a linha de arrastar](docs/compare-desktop.png)

## O que precisa

- **Python 3.9 ou mais novo.** Nada mais do pip.
- **ffmpeg** (recomendado) para miniaturas, onda do áudio e cópias leves. Sem ele o vídeo toca, mas o navegador pode não abrir ProRes ou arquivo muito grande.
- **cloudflared** para o link de fora. Não precisa se a revisão for só na sua rede ou se você usar seu próprio túnel.
- Mac ou Linux. `retake service` (ligar junto com o computador) é só no Mac. No Linux, use systemd ou outro gerenciador para rodar `retake serve --share`.

## App para Mac

[Baixe o Retake.dmg](https://github.com/rafabittt/retake/releases/latest/download/Retake.dmg), arraste o Retake para Aplicativos e abra. O painel abre numa janela própria, já como dono, e o Retake fica no Launchpad e no Dock como qualquer outro app.

- Ele roda o mesmo Retake deste repositório (vem dentro do app), então tudo o que está abaixo continua valendo.
- Se o servidor do Retake já estiver rodando (por exemplo pelo `retake service`), o app só se conecta a ele.
- Fechar a janela ou sair do app não desliga o servidor, então os links dos clientes continuam funcionando. `retake stop` desliga.
- Precisa do macOS 13 ou mais novo e do Python 3.9+. Se faltar o Python, o app oferece instalar as ferramentas de linha de comando grátis da Apple. Para miniaturas e o link de fora, rode também `brew install ffmpeg cloudflared`.
- **Conectar o Claude** (menu Retake, ou o cartão no fim do painel) liga o Retake ao Claude Code e ao app do Claude com um clique. Depois é só pedir ao Claude: "cria um link de revisão com os vídeos de ~/Renders/Acme".
- Para usar o comando `retake` no Terminal, instale também o CLI (abaixo).

## Como usar

O jeito mais fácil é pedir ao Claude: *"cria um projeto no Retake com a pasta X e me dá o link do cliente"*.

Pelo terminal:

```bash
brew install ffmpeg cloudflared
```

```bash
pipx install retake-review
```

```bash
retake new "Lançamento Acme" ~/Videos/acme
```

```bash
retake start --share
```

```bash
retake open
```

```bash
retake link lancamento-acme
```

O último comando mostra o link para mandar ao cliente. `retake open` abre o painel no seu navegador já como dono: lá você vê os projetos, liga e desliga o link de fora e copia os links. Faça uma vez em cada navegador.

O Retake está no [PyPI](https://pypi.org/project/retake-review/) como `retake-review` (`pip install retake-review` também funciona); o comando é `retake`.

Sem pipx: `git clone https://github.com/rafabittt/retake`, entre na pasta e use `bin/retake` no lugar de `retake`.

Para testar sem vídeo de verdade: `scripts/make-demo.sh` e depois `retake new "Demo" demo`.

## Para editores de vídeo (sem IA)

Não precisa de agente de IA. Se você edita no CapCut, Premiere, Final Cut ou outro programa:

1. Crie um projeto com a pasta para onde você exporta e mande o link para o cliente.
2. Exporte o corte nessa pasta como `nome_v1.mp4` (vídeos longos funcionam; arquivos grandes ganham uma cópia leve para a revisão).
3. Abra o projeto no Retake. Cada nota mostra o tempo, o quadro e o desenho; clique nela para ir até lá.
4. Ajuste no seu editor, exporte `nome_v2.mp4` na mesma pasta e aperte **Marcar corrigida** em cada nota (dá para responder também).
5. O cliente vê a v2 no mesmo link, compara com a v1 e aprova cada ajuste, ou diz que ainda está lá.

## Para o agente

As notas ficam em `<pasta do projeto>/review/<vídeo>.json`, com a foto de cada quadro em `review/<vídeo>/note_<n>.jpg`. Comandos principais:

```bash
retake notes lancamento-acme                       # o que falta fazer
retake reply lancamento-acme reel 3 "Aumentei o logo em 30%" --fixed --as Claude
retake publish ~/renders/reel.mp4 --project lancamento-acme --video reel    # vira reel_v3.mp4
```

Servidor MCP: o seu agente controla o Retake sem mexer na janela. Ele cria projetos, gera o link do cliente (liga o link de fora sozinho) e trabalha nas notas.

```bash
claude mcp add --scope user retake -- retake mcp
```

Se instalou pelo git clone: `claude mcp add --scope user retake -- /caminho/para/retake/bin/retake mcp`. Com o app do Mac, use **Retake › Conectar o Claude…** (ele configura também o app do Claude).

Ferramentas: `create_project` (projeto a partir de uma pasta, já com o link), `get_link`, `new_link` (troca um link vazado), `sharing_status`, `list_projects`, `list_notes`, `get_note`, `reply_note`, `set_note_status`, `publish_version`. O agente pode marcar como corrigida; só pessoa aprova.

## Onde roda

No seu computador. O link de fora é um túnel grátis da Cloudflare (sem conta). Dois avisos:

- **O computador precisa estar ligado** para o link abrir. Enquanto o túnel está ligado, o Mac não dorme sozinho (fechar a tampa ainda faz dormir). `retake service install` faz o Retake ligar sozinho quando você entra no Mac.
- **O endereço do túnel grátis muda** quando ele religa (por exemplo, depois de reiniciar o Mac). Aí é só copiar o link de novo na tela do Retake. Para um endereço fixo, rode seu próprio túnel (túnel fixo da Cloudflare com domínio, ou Tailscale Funnel) e coloque o endereço em `~/.retake/config.json`: `{"public_url": "https://revisao.seudominio.com"}`.

Uma versão na nuvem, sempre ligada, está nos planos.

## Segurança

**Link do cliente**
- Cada link de projeto tem um código secreto longo (24 caracteres). Quem tiver o link vê aquele projeto e escreve notas: trate como documento privado.
- O link não expira. `retake newlink <projeto>` troca o código e o link antigo para de abrir na hora.
- O convidado só vê os vídeos e notas daquele projeto. A lista de projetos, os ajustes e o resto do computador nunca abrem pelo link do cliente.

**Acesso do dono**
- O servidor só escuta em `127.0.0.1`. O painel precisa de duas coisas: o pedido vir deste computador (não pelo túnel nem por proxy) e um cookie de dono.
- O cookie vem do `retake open`, que lê uma chave aleatória em `~/.retake/owner.key` (só o seu usuário lê). Outros usuários ou páginas abertas no mesmo computador não viram dono sem essa chave.
- Se você colocar seu próprio proxy na frente do Retake, faça ele mandar `X-Forwarded-For` ou `Forwarded`, para pedido de fora nunca parecer local.

**Limites**
- Notas por convidado: 30 por minuto por pessoa e 120 por minuto por link. Passou disso, a página pede para esperar.
- 500 notas por vídeo, 200 respostas por nota, 3 MB por foto de quadro e 500 MB de fotos por projeto. Se passar da cota, a nota fica sem a foto.

**Apagar**
- O convidado só apaga notas que escreveu no mesmo navegador (um código aleatório guardado ali; só o resumo dele é salvo). O dono apaga qualquer nota.
- Nota apagada não some: vai para `review/_deleted/<vídeo>.jsonl`, com a foto do quadro.

**O que é conferido**
- Tudo que o convidado escreve aparece como texto, nunca como HTML. As páginas usam uma política de segurança (CSP) rígida, com uma senha única por página para os scripts.
- Caminhos de arquivo precisam ficar dentro da pasta do projeto; atalhos (symlinks) que apontam para fora não são servidos.
- Desenhos são conferidos um por um (coordenadas presas ao quadro) e a foto do quadro precisa ser um JPEG de verdade.

## Mais apps grátis

Outros apps de Mac grátis e open source do mesmo autor: [rafabitt.com.br](https://rafabitt.com.br/).

## Licença

Feito por [Rafael Bittencourt (@rafabittt)](https://github.com/rafabittt). MIT © 2026 Marcai Tecnologia Ltda. Veja [LICENSE](LICENSE).
