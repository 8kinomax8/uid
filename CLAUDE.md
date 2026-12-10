# Fanfare UID — guide du projet

Ce dépôt contient le site statique Astro de l’Union Instrumentale Delémont, son extension WordPress `uid-headless` et le système de publication DEV. Il n’y a pas de serveur Node.js sur Plesk : GitHub Actions construit Astro avec Node.js 24, puis envoie uniquement le résultat statique vers Plesk par SSH/rsync.

Ce document décrit l’architecture réellement présente dans ce dépôt. Les secrets, identifiants de pages WordPress et clés privées restent hors du dépôt.

## Vue d’ensemble

```text
Éditeur WordPress DEV
        │ sauvegarde, média, publication ou suppression
        ▼
uid-headless crée un marqueur privé dans cms-state/
        │ WP-Cron chaque minute, si l’automatisation est activée
        ▼
GitHub Actions sur main
        │ tests PHP + tests Astro + build depuis l’API WordPress DEV
        ▼
artifact statique + manifeste SHA-256
        │ SSH restreint + rsync vers staging privé
        ▼
Plesk publie les seuls fichiers gérés par Astro dans dev.fanfareuid.ch
```

La production `fanfareuid.ch` est hors périmètre. Le système ne publie que sur `dev.fanfareuid.ch`.

## Répertoires importants

| Chemin dans le dépôt | Rôle |
| --- | --- |
| `astro/` | Site Astro, GSAP, styles, tests frontend et client REST WordPress |
| `wordpress/uid-headless/` | Extension WordPress sur mesure |
| `wordpress/cpt-ui.json` | Export CPT UI du type de contenu `evenements` |
| `deploy/actions.py` | Actions exécutées dans GitHub Actions |
| `deploy/uid-publish.sh` | Publication atomique exécutée sur Plesk, dans le chroot SSH |
| `deploy/uid-ssh-gate.sh` | Commande SSH forcée de la clé GitHub |
| `deploy/server.dev.example.env` | Modèle de configuration privée Plesk |
| `.github/workflows/uid-dev.yml` | Workflow de build, validation, publication et rollback DEV |
| `docs/wordpress-plesk.md` | Procédure détaillée d’installation et de diagnostic |

## Frontend Astro

Astro produit du HTML statique complet. Aucun événement n’est chargé dans le navigateur : WordPress est interrogé pendant le build seulement.

`astro/src/lib/wordpress.ts` est le contrat d’accès CMS.

- L’API autorisée en DEV est exclusivement `https://dev.fanfareuid.ch/wordpress/wp-json/wp/v2`.
- Les trois pages WordPress configurées par variables sont Lutins, Aventuriers et Agenda.
- `getEvents()` parcourt toutes les pages REST avec 100 éléments par page, valide les réponses, charge les médias avec cache/déduplication, filtre les événements dont la journée suisse est passée et les trie dans `Europe/Zurich`.
- Les dates WordPress sont au format `Y-m-d H:i:s`. Le changement d’heure suisse est interprété explicitement et une date locale inexistante fait échouer le build.
- Les descriptions et titres sont rendus comme texte, sans HTML non fiable.
- Une erreur CMS, une URL invalide ou un média hors du domaine DEV fait échouer le build. Le site déjà publié reste donc en place.
- Les requêtes ont un délai de 15 secondes et jusqu’à trois tentatives. Les redirections sont refusées.

L’accueil est actuellement construit dans cet ordre :

1. Le nom de la fanfare en grand et le prochain événement, précédé de « Notre prochain événement ».
2. Le soutien aux nouveaux uniformes, ou l’actualité configurée dans WordPress.
3. La jeunesse.
4. Tous les événements à venir.

Quand plusieurs événements sont prévus, le bouton « Tous les événements » du premier bloc mène à la liste située en bas de l’accueil. La page Agenda affiche seulement l’intégration Google Calendar, sans cartes d’événements ni lien « Ouvrir le calendrier ».

Les pages Agenda, Contact et Mentions légales n’ont pas de grande hero avec image. Les images de la page Photos sont différées afin de ne pas saturer une connexion lente. Le curseur baguette est neutralisé dans l’iframe Google Calendar.

Les sessions découverte sont affichées seulement lorsqu’elles sont activées. Elles incluent « Gratuit et sur inscription ». La fiche des Aventuriers ne contient pas le bloc « Responsable formation ». La page Soutien place la recherche de financement des uniformes 2026–2028 avant La Partition et le concert annuel.

## WordPress DEV

### Prérequis

- WordPress DEV : `https://dev.fanfareuid.ch/wordpress/`
- CPT UI et ACF gratuit installés.
- CPT `evenements` importé depuis `wordpress/cpt-ui.json` et exposé dans REST.
- Extension `uid-headless` copiée sous `wordpress/wp-content/plugins/uid-headless/` puis activée.

Le groupe ACF est chargé localement par `uid-headless.php` depuis `acf-fields.json`. Il ne faut pas l’importer une deuxième fois dans ACF.

L’extension crée le rôle `Responsable UID` (`uid_editor`) et offre le menu d’administration « Site UID », avec des liens directs vers les trois pages et l’état de la dernière publication.

### Contenus WordPress

| Type | Champs nécessaires pour publier |
| --- | --- |
| Événement | Titre, image mise en avant, `description`, `date_heure`, `lieu` |
| Événement facultatif | `lien_externe`, uniquement en HTTP ou HTTPS |
| Galerie d’événement | `uid_gallery_ids`, sélection native de médias, ajout/retrait/réorganisation |
| Session Lutins/Aventuriers activée | `session_affiche`, `session_date`, `session_heure_debut`, `session_heure_fin`, `session_inscription_url` |
| Session facultative | `session_description` |
| Agenda | `google_calendar_id`, un identifiant de calendrier Google public par ligne |

Le calendrier accepte plusieurs identifiants et Astro génère une seule iframe Google, en français et dans le fuseau `Europe/Zurich`. Les événements WordPress servent l’accueil, Google Calendar sert l’agenda. Aucune synchronisation entre les deux n’est effectuée.

La page Agenda WordPress porte aussi l’actualité de l’accueil :

- `home_feature_mode=uniforms` ou valeur absente utilise la campagne des nouveaux uniformes.
- `custom` exige titre, description, URL, texte du bouton et, éventuellement, une image.
- `hidden` masque l’actualité sans masquer les événements.

### Configuration `wp-config.php` DEV

Les chemins PHP/Plesk sont complets. Ils ne doivent pas être remplacés par les chemins du chroot SSH.

```php
define('UID_DOCUMENT_ROOT', '/home/httpd/vhosts/fanfareuid.ch/dev.fanfareuid.ch');
define('UID_STATE_DIR', '/home/httpd/vhosts/fanfareuid.ch/private/uid-dev/cms-state');
define('UID_DEPLOY_ENVIRONMENT', 'development');
define('UID_LUTINS_PAGE_ID', ID_PAGE_DEV_LUTINS);
define('UID_AVENTURIERS_PAGE_ID', ID_PAGE_DEV_AVENTURIERS);
define('UID_CALENDAR_PAGE_ID', ID_PAGE_DEV_AGENDA);
define('UID_CMS_HMAC_SECRET', 'SECRET_HEXADECIMAL_64_CARACTERES');
define('UID_GITHUB_TOKEN', 'TOKEN_GITHUB_FINE_GRAINED');
define('UID_GITHUB_DEPLOY_ENABLED', false);
```

`UID_CMS_HMAC_SECRET` est créé avec `openssl rand -hex 32`. C’est une chaîne hexadécimale de 64 caractères et doit être identique au secret GitHub `UID_CMS_HMAC_SECRET`. Le token GitHub est un fine-grained token limité au dépôt `8kinomax8/uid`, avec la permission `Actions: write`.

Pour activer les reconstructions provenant de WordPress après un premier déploiement validé, passer `UID_GITHUB_DEPLOY_ENABLED` à `true` et définir la variable de dépôt GitHub `UID_DEV_AUTO_DEPLOY=true`.

WordPress écrit un marqueur `pending-UUID.json` dans `cms-state` pour les sauvegardes, publications, dépublications, suppressions et médias. Une tâche WP-Cron essaie chaque minute de lancer le workflow. Configurer Plesk pour appeler chaque minute :

```text
https://dev.fanfareuid.ch/wordpress/wp-cron.php
```

Ne pas dépendre des visites du site pour WP-Cron.

## Signature entre GitHub et WordPress

L’endpoint privé est :

```text
POST /wordpress/wp-json/uid-headless/v1/deployment
```

Il prend les opérations `snapshot`, `ack` et `fail`. GitHub capture un snapshot des marqueurs avant un build de déploiement, puis les acquitte seulement après une publication réussie. Les changements arrivés durant le build restent en attente.

Chaque requête contient les en-têtes `X-UID-Time`, `X-UID-Nonce`, `X-UID-Signature` et `Content-Type: application/json`. La signature est :

```text
HMAC-SHA256(secret texte, timestamp + "\\n" + nonce + "\\n" + corps JSON UTF-8 brut)
```

Le timestamp est accepté pendant cinq minutes et chaque nonce ne peut servir qu’une fois. Le secret, les tokens GitHub et les signatures complètes ne sont jamais affichés dans les logs. `deploy/actions.py` classifie les erreurs sans révéler de données sensibles.

## GitHub Actions

Le workflow est `.github/workflows/uid-dev.yml`, nommé **UID DEV — build and deploy**.

- Déclencheurs : push sur `main`, planification à 23:15 et 00:15 UTC, ou lancement manuel.
- Le cron de 00:15 UTC est une reprise : le job `nightly-gate` lit l’API GitHub (`actions: read`) et ne lance `development` que si le run planifié de 23:15 a échoué, a été annulé ou n’existe pas. En cas d’erreur de l’API, la reprise est lancée.
- Concurrence : groupe unique `uid-development`, sans annulation du build déjà en cours.
- Runner : Ubuntu avec Node.js 24 et PHP 8.3.
- Le build vérifie les contrats PHP, exécute `npm ci`, `npm run check`, `npm test`, `npm run test:build`, construit Astro, contrôle le manifeste et conserve l’artifact 14 jours.
- Le workflow ne publie pas quand il est lancé avec `action=validate`.
- Un push, un cron ou un déclenchement WordPress ne publie que si `UID_DEV_AUTO_DEPLOY=true`.
- Le premier déploiement exige `workflow_dispatch`, `action=deploy`, `source=manual` et `first_deployment=true`.

L’environnement GitHub `development` doit être limité à `main` et contenir :

| Secret | Usage |
| --- | --- |
| `DEV_SSH_PRIVATE_KEY` | Clé Ed25519 dédiée à DEV |
| `DEV_SSH_KNOWN_HOSTS` | Clé hôte vérifiée pour `[ananke.kreativmedia.ch]:2121` |
| `UID_CMS_HMAC_SECRET` | Même secret que dans `wp-config.php` DEV |

Les variables GitHub de l’environnement `development` sont `DEV_WORDPRESS_LUTINS_PAGE_ID`, `DEV_WORDPRESS_AVENTURIERS_PAGE_ID` et `DEV_WORDPRESS_CALENDAR_PAGE_ID`. La variable `UID_DEV_AUTO_DEPLOY` est une variable du dépôt, pas une variable d’environnement.

Le build est verrouillé à l’API DEV et bloque une URL API ou un média issu de la production.

## Plesk, chroot SSH et publication

Il n’y a ni Node.js, ni npm, ni Git requis sur Plesk. Bash, rsync et OpenSSL sont utilisés.

| Élément | Vue SSH chrootée | Vue PHP/Plesk |
| --- | --- | --- |
| Racine DEV | `/dev.fanfareuid.ch` | `/home/httpd/vhosts/fanfareuid.ch/dev.fanfareuid.ch` |
| WordPress DEV | `/dev.fanfareuid.ch/wordpress` | `/home/httpd/vhosts/fanfareuid.ch/dev.fanfareuid.ch/wordpress` |
| Répertoire privé | `/private/uid-dev` | `/home/httpd/vhosts/fanfareuid.ch/private/uid-dev` |

La connexion SSH est `fanfareuid@ananke.kreativmedia.ch`, port `2121`. Tout script lancé par SSH doit employer uniquement les chemins de la colonne « Vue SSH chrootée ».

Le répertoire privé doit contenir :

```text
/private/uid-dev/
├── bin/          uid-publish.sh et uid-ssh-gate.sh
├── incoming/     staging rsync
├── releases/     trois releases statiques conservées
├── state/        manifeste courant, historique, initialisation
├── cms-state/    marqueurs WordPress, snapshots et état
└── server.env    configuration privée
```

`server.env` doit être le contenu suivant, en mode 0600 :

```sh
UID_TARGET_HOST=dev.fanfareuid.ch
UID_DOCUMENT_ROOT='/dev.fanfareuid.ch'
UID_PRIVATE_DIR='/private/uid-dev'
```

La racine DEV doit contenir un fichier régulier `.uid-dev-target` avec exactement `dev.fanfareuid.ch`. Il sert d’attestation et n’est jamais modifié par la publication.

Les scripts `uid-publish.sh`, `uid-ssh-gate.sh` et `server.env` doivent être installés dans `/private/uid-dev/`. Les scripts n’emploient pas `mktemp`. Ils créent les fichiers temporaires avec une réservation atomique par `mkdir`, rejettent les collisions et liens symboliques, et nettoient uniquement les fichiers qu’ils possèdent.

La clé SSH GitHub est limitée dans `authorized_keys` à :

```text
command="/usr/bin/bash /private/uid-dev/bin/uid-ssh-gate.sh",no-agent-forwarding,no-port-forwarding,no-X11-forwarding,no-pty ssh-ed25519 CLE_PUBLIQUE uid-github-dev
```

Le garde n’accepte que `check`, `prepare`, `publish`, `rollback` et rsync vers `/private/uid-dev/incoming/RUN-ATTEMPT/`. Il refuse un shell, les chemins publics, les options rsync dangereuses et les syntaxes inattendues.

### Ce que fait une publication

1. GitHub crée un manifeste SHA-256 de `astro/dist`.
2. GitHub demande au serveur de créer un répertoire de staging privé avec un identifiant `RUN-ATTEMPT`.
3. Rsync envoie les fichiers dans ce staging, sans `--delete` et jamais dans la racine web.
4. Plesk vérifie le manifeste, les empreintes, les types de fichiers et l’absence de liens symboliques.
5. Le script refuse notamment `/wordpress/`, les fichiers PHP, sources, secrets, maps et fichiers inconnus hors manifeste.
6. Il conserve une transaction et une sauvegarde des fichiers gérés avant toute écriture.
7. Il publie d’abord les assets puis le HTML.
8. Il ne supprime que les anciens fichiers listés dans le précédent manifeste. Il ne touche jamais à WordPress, `.uid-dev-target`, aux fichiers non gérés ni à la production.
9. Les fichiers Astro publics reçoivent 0644 et leurs répertoires publics 0755. Les dossiers privés, secrets et temporaires conservent des droits restrictifs.
10. Les trois dernières releases sont conservées pour rollback.

L’empreinte SHA-256 utilise `sha256sum`, puis `shasum`, sinon `/usr/bin/openssl dgst -sha256`. La sortie OpenSSL est normalisée et contrôlée comme une chaîne hexadécimale minuscule de 64 caractères.

Vérification non destructive depuis SSH :

```sh
/usr/bin/bash /private/uid-dev/bin/uid-publish.sh \
  /private/uid-dev/server.env check
```

## Premier déploiement DEV

1. Sauvegarder les fichiers, la base WordPress DEV et les réglages de redirection.
2. Installer les scripts et l’extension, puis vérifier la commande `check`.
3. Configurer les secrets et variables GitHub, mais laisser les deux automatismes désactivés.
4. Lancer manuellement le workflow avec `action=validate`, `source=manual`, `first_deployment=false`.
5. Examiner l’artifact. Contrôler la racine DEV avant publication. Le premier déploiement refuse un fichier non géré qui entrerait en collision, même `index.html`.
6. Après validation humaine, lancer `action=deploy`, `source=manual`, `first_deployment=true`.
7. Vérifier l’accueil, les pages jeunesse, l’agenda, les médias et `/wordpress/wp-admin/`.
8. Activer ensuite `UID_DEV_AUTO_DEPLOY=true` et `UID_GITHUB_DEPLOY_ENABLED=true` si les déploiements automatiques sont souhaités.

## Rollback

Dans le workflow GitHub, lancer manuellement `action=rollback`, puis renseigner le champ `release` avec un identifiant retenu au format `RUN-ATTEMPT`. Le script refuse une release absente de l’historique conservé. Le rollback réapplique le manifeste et les fichiers de cette release en conservant les mêmes protections de chemins, de signature et de permissions.

Pour revenir temporairement à l’ancien site WordPress, restaurer séparément la sauvegarde des fichiers et de la base prise avant bascule, puis remettre la redirection seulement après vérification. Ce n’est pas le rollback Astro.

## Tests et commandes locales

Depuis `astro/` :

```sh
ASTRO_TELEMETRY_DISABLED=1 npm run check
npm test
npm run test:build
ASTRO_TELEMETRY_DISABLED=1 npm run build
```

`npm run test:build` place volontairement ses répertoires temporaires sous `astro/.astro/` afin d’éviter l’erreur `EXDEV` rencontrée lorsque Astro déplaçait des assets entre volumes différents sur GitHub Actions.

Les tests couvrent notamment la pagination au-delà de 100 événements, les dates suisses et changement d’heure, les états vide/erreur, les sessions désactivées, les multiples calendriers, les données CMS invalides, les contrats PHP de signature et les protections de publication Python/Bash.

Avant toute modification du déploiement, conserver ces règles : ne pas désactiver HMAC, ne pas assouplir le garde SSH, ne pas rsync directement vers la racine web, ne pas activer `--delete`, ne pas employer les chemins PHP dans une commande SSH, et ne jamais publier vers la production.
