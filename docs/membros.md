# STAR-118a: notícias para membros

Esta fatia cobre artigos. Artigos novos nascem com visibilidade `membros`; a migração conserva públicos os artigos anteriormente publicados. O cadastro aberto está desligado. Um usuário ativo só tem acesso de membro quando pertence ao grupo `stargate-membros` e o grupo contém exatamente uma conta; configuração ambígua falha fechada. Não provisionar até Patrick informar sua identidade por canal autorizado. O comando `provisionar_membro --username IDENTIDADE` recebe a senha pela entrada padrão, valida contas existentes e recusa um segundo membro. Não passar senhas em argumentos, arquivos, variáveis ou logs.

No admin, a ação de cópia cria outro artigo como rascunho de membros, com campos e conjunto de relações próprios; a publicação do original permanece intacta. Alterações e exclusões de artigos públicos são bloqueadas no admin. Autor, tema e fonte ligados a qualquer artigo público são compartilhados e ficam somente leitura no admin, inclusive sem edição e exclusão em lote. Para alterar uma relação da cópia, associe outro registro; não modifique o compartilhado. A geração de áudio ignora artigos públicos. A passagem de uma cópia a público é uma escolha explícita de um membro no admin e cria uma nova URL; esta fatia não substitui a URL do original.

Limites: posts imersivos, séries, episódios, grafos e seus importadores não estão incluídos nesta fatia. Não utilizar esta entrega como controle de acesso para esses conteúdos. URLs externas de imagem e áudio não são protegidas pela aplicação: só usar recursos já públicos ou armazenamento privado com autorização independente; não colocar dados privados em URLs públicas. Scripts externos, SQL direto e outros caminhos não cobertos devem permanecer desativados para alteração de conteúdo público até receberem guardas próprias. A provisão de identidade real e a política de mídia privada dependem de configuração operacional posterior.

Os nomes e slugs dos temas integram o menu público; não os utilize para guardar informação confidencial. Ao gerar áudio de artigo de membros, o provedor externo recebe o texto e pode disponibilizar a mídia fora deste controle: use somente provedores e armazenamento autorizados para conteúdo privado.

## STAR-118b · Imersivos

Séries, episódios, posts e grafos nascem em Membros. A migração conserva o
acervo publicado. As rotas e o sitemap respeitam a visibilidade do conteúdo
e dos vínculos. Use o login Django da conta designada para visualizar Membros.
O site não oferece feed RSS ou Atom.

O admin do titular permite copiar um post com todos os seus atos para uma
URL de membros. Os registros públicos permanecem somente leitura. Para
revisar um grafo público, importe a revisão com outro slug. Promoção para
Público exige a escolha explícita de visibilidade pelo titular no admin.

Arquivos novos de séries e episódios ficam na pasta irmã de `MEDIA_ROOT`
com o sufixo `-membros`. Em produção, reserve para ela um volume persistente
gravável pelo app, fora de qualquer alias público. O Django entrega esses
arquivos por `/midia-membros/` após autorização. URLs públicas antigas são
preservadas. Retire anexos privados antes de promover um registro para
Público. Envio externo pelo importador e resolução de áudio ou vídeo
externos em grafos privados ficam indisponíveis. O streaming privado local
não oferece navegação por intervalos HTTP.
