# Radar de Veículos – Bebedouro-SP + 100 km

Robô que roda sozinho **a cada 30 minutos, 24h por dia, de graça** (no GitHub) e busca carros, motos e caminhões
anunciados na **OLX, Webmotors e Mercado Livre** num raio de 100 km de Bebedouro. Os resultados aparecem num
**painel no celular**, ordenados do **mais perto para o mais longe**, com filtros de marca, modelo, versão, cor,
ano, preço, km, distância, site e particular/loja. Anúncios novos ganham a etiqueta **NOVO** e quedas de preço
aparecem como "↓ baixou de R$ …".

## Como colocar no ar (uns 10 minutos, melhor pelo computador)

1. Crie uma conta grátis em **github.com**.
2. Clique em **+ → New repository**. Nome: `radar-veiculos`. Marque **Public** (precisa ser público para ser grátis).
   Clique em **Create repository**.
3. Na página do repositório, clique em **uploading an existing file** e arraste **todo o conteúdo** desta pasta
   (descompactada). Clique em **Commit changes**.
   - A pasta `.github` às vezes não sobe arrastando. Se não aparecer no repositório, crie pelo site:
     **Add file → Create new file**, nome `.github/workflows/buscar.yml`, e cole o conteúdo do arquivo.
4. Vá em **Settings → Actions → General → Workflow permissions**, marque **Read and write permissions** e salve.
5. Vá em **Settings → Pages**. Em *Source* escolha **Deploy from a branch**, branch **main**, pasta **/docs**. Salve.
6. Vá na aba **Actions**, clique em **Buscar veículos → Run workflow** para rodar a primeira vez.
7. Em 1–2 minutos o painel fica em: `https://SEU-USUARIO.github.io/radar-veiculos/`
   No iPhone: abra no Safari → Compartilhar → **Adicionar à Tela de Início** (vira um "app").

Depois disso ele roda sozinho a cada 30 min. O painel se atualiza a cada 5 min quando está aberto.

## Só anúncios no ar, e os de hoje primeiro

- A cada 30 minutos o robô confere todos os sites. **O painel só mostra o que estava anunciado naquela conferência.**
  Carro que saiu do site (vendido ou retirado) some do painel na próxima rodada. Se um site falhar, os carros
  dele não aparecem até voltar a funcionar — melhor faltar do que mostrar carro que pode não existir mais.
- O painel abre em **Hoje**: só o que foi publicado hoje (OLX, Webmotors e Mercado Livre informam a data) ou que
  apareceu hoje no site da loja. Há botões para 24 horas, 3 dias, 7 dias e Tudo.
- Na primeira rodada o robô fotografa o estoque que já existia e marca como "Estoque antigo". A partir daí,
  todo carro que aparecer em qualquer site entra como novo, com a hora em que entrou.

## De onde vêm os anúncios

- **Portais com raio de 100 km:** Webmotors (até ~1.900 anúncios por rodada), OLX (região de Rio Preto e de Ribeirão,
  com Bebedouro primeiro) e Mercado Livre (cidade por cidade da região).
- **Agregadores com nome da loja:** iCarros e Mobiauto, por cidade (Bebedouro, Barretos, Catanduva, Jaboticabal,
  Ribeirão Preto, Olímpia, Monte Azul). Pegam o estoque de praticamente todas as lojas que anunciam nesses sites.
- **Site próprio das lojas de Bebedouro:** D'Thales (AutoCerto), Eldorado (Boom Sistemas), Claudião, além das páginas
  de Gustavo Alexandre Multimarcas, Karrão, KsR, Videira e Vecol.
- O mesmo carro anunciado em vários sites aparece **uma vez só**, com "também em: …".

## Como adicionar uma loja

No `config.json`, dentro de `"lojas"`, copie um bloco e troque os dados. Exemplos:

```json
{ "nome": "Nova Loja Veículos", "cidade": "Bebedouro", "plataforma": "autocerto",
  "url": "https://www.novaloja.com.br/Veiculos", "telefone": "(17) 99999-9999" }
```

- Site feito pela **AutoCerto** (rodapé "Desenvolvido por AutoCerto") → `"plataforma": "autocerto"`
- Site da **Boom Sistemas** → `"plataforma": "boom"`
- Página da loja na **Mobiauto** → `"plataforma": "mobiauto"` com o link da loja
- Outro tipo de site: o robô tenta ler sozinho. Se a loja aparecer com 0 veículos, me mande o link que eu ajusto.

O `telefone` faz aparecer o botão de **WhatsApp** com mensagem pronta no cartão do carro.
Em `"contatos_lojas"` dá para colocar telefone de lojas que o robô achou pelos portais.
Em `"minha_loja"` fica o nome da sua loja: seus carros ganham a etiqueta "SEU ESTOQUE" e podem ser escondidos.

## Pedidos de clientes com aviso no celular

Quando um cliente pedir um carro que você não tem:
1. Digite na busca o que ele quer (ex.: "strada") e ajuste os filtros (ano, preço, cor…).
2. Toque em **+ Novo pedido**, coloque nome e telefone do cliente e salve.
3. Se já tiver carro no ar, o pedido fica verde e mostra quantos. Se não tiver, o robô confere a cada 30 min e,
   **quando aparecer, chega uma notificação no seu celular** com o carro, a loja, o preço e o nome/telefone do cliente.
4. No pedido tem botão de **WhatsApp do cliente** (mensagem pronta avisando que achou) e **Atendido**.

### Ligar os avisos (uma vez só, ~5 minutos)

1. **Senha dos pedidos:** invente uma senha (ex.: `Dthales#2026`). No GitHub, vá em
   **Settings → Secrets and variables → Actions → New repository secret**, nome `PEDIDOS_SENHA`, valor = a senha.
2. **Chave do GitHub** (para o painel salvar os pedidos): no GitHub, clique na sua foto → **Settings →
   Developer settings → Personal access tokens → Fine-grained tokens → Generate new token**.
   Em *Repository access* escolha **Only select repositories → radar-veiculos**. Em *Permissions → Contents*
   escolha **Read and write**. Gere e copie o código (`github_pat_...`).
3. **App de notificação:** instale o app **ntfy** (grátis, App Store ou Play Store).
4. No painel, toque em **⚙️**, cole a chave do GitHub, digite a mesma senha do passo 1 e toque em **Salvar e testar**.
   Copie o "canal de notificação" que aparece, abra o app ntfy → **+** → cole o canal → **Inscrever**.
   Chega uma notificação de teste.

Para usar em outro celular (vendedores), faça só o passo 4 nele com a mesma chave e senha.

**Privacidade:** nome e telefone dos clientes ficam criptografados (AES-256) no arquivo `docs/data/pedidos.enc`.
Mesmo com o repositório público, ninguém lê sem a senha. A chave do GitHub e a senha ficam só nos aparelhos que você
configurou — não empreste o celular configurado e, se perder, apague a chave no GitHub e gere outra.
O canal do ntfy é um nome aleatório; só quem souber esse nome recebe os avisos.

## Mercado Livre (se aparecer "falhou")

A API do Mercado Livre às vezes exige login. Se a bolinha do Mercado Livre ficar vermelha no painel:
crie um app grátis em developers.mercadolivre.com.br, gere um *access token* e salve em
**Settings → Secrets and variables → Actions → New repository secret** com o nome `ML_ACCESS_TOKEN`.

## Ajustes (arquivo `config.json`)

- `raio_km`: distância máxima (padrão 100).
- `dias_para_remover_anuncio_sumido`: só controla o histórico interno (para saber se um carro que voltou é antigo);
  o painel nunca mostra anúncio que não está no ar.
- `paginas`: quantas páginas ler em cada site por rodada (mais páginas = mais anúncios, mais lento).
- `ativo`: `false` desliga um site.
- `urls` da OLX: dá para trocar/adicionar regiões ou categorias (ex.: utilitários, máquinas agrícolas).

## O que é bom saber

- Nem toda loja anuncia na internet. Loja que só posta no Instagram/WhatsApp não é coberta.
- **Facebook Marketplace não dá para automatizar** (exige login e bloqueia robôs). O painel tem um atalho para
  abrir o Marketplace e outros sites na mão.
- Sites como OLX e Webmotors às vezes **bloqueiam acessos vindos de servidores**. Quando isso acontece, a fonte
  aparece com bolinha vermelha no topo do painel e as outras continuam funcionando. Se algum site mudar o
  layout, o código daquele site (pasta `scraper/fontes`) precisa de ajuste.
- O GitHub pode atrasar alguns minutos os horários agendados em momentos de muito uso.
- A distância é calculada de centro de cidade a centro de cidade (em linha reta).
- Use para consulta pessoal e respeite os termos de uso de cada site.

## Testar sem internet

`python -m scraper.main --demo` gera 90 anúncios de exemplo para ver o painel (`docs/index.html`).
