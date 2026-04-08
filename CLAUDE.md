# ZYB Esport - Site Web

## Description
Site vitrine de l'equipe esport ZYB (League of Legends), fondee par Nisqy. LFL Spring 2026.

**URL production** : https://teamzyb-esport.lol/
**Maillot** : https://zyb-maillot.fr/

## Stack technique
- **Eleventy (11ty) v3** - Static site generator avec templates Nunjucks
- **CSS3 custom** (`src/assets/css/style.css`, variables CSS)
- **JavaScript vanilla** (`src/assets/js/main.js`)
- **Fonts self-hosted** : Inter + Orbitron dans `src/assets/fonts/`
- **Schema.org JSON-LD** sur 13/16 pages

## Commandes
```bash
npm run dev     # Serveur de dev avec hot reload
npm run build   # Build statique dans _site/
npm run clean   # Nettoyer le dossier _site/
```

## Structure du projet
```
/
├── src/                              # Sources 11ty
│   ├── _includes/
│   │   ├── layouts/
│   │   │   ├── base.njk             # Layout principal (head, nav, footer)
│   │   │   └── article.njk          # Layout articles blog
│   │   └── partials/
│   │       ├── nav.njk              # Navigation (variable navActive)
│   │       └── footer.njk           # Footer
│   ├── assets/                       # Copie statique vers _site/
│   │   ├── css/style.css
│   │   ├── fonts/                    # Inter + Orbitron (woff2)
│   │   ├── images/
│   │   └── js/main.js
│   ├── index.njk                     # Page d'accueil
│   ├── equipe/index.njk              # Roster (Wao, Manaty, Nisqy, Jezu, Riippp)
│   ├── resultats/index.njk           # Resultats/classement LFL Spring 2026
│   ├── calendrier/index.njk          # Calendrier des matchs LFL Spring 2026
│   ├── archives/index.njk            # Archives saisons (Invitational, Spring Dawn)
│   ├── maillot/index.njk             # Page maillot (design ArtsOfHorus)
│   ├── a-propos/index.njk            # A propos / histoire
│   ├── contact/index.njk             # Contact
│   ├── blog/
│   │   ├── index.njk                 # Liste des articles (16 articles)
│   │   ├── zyb-vs-ici-japon-premier-match/
│   │   ├── lfl-spring-2026-zyb-de-retour/
│   │   ├── calendrier-lfl-spring-2026/
│   │   ├── maillot-officiel-artsofhorus/
│   │   ├── spring-dawn-tournament-zyb-3e/
│   │   ├── dix-equipes-lfl-spring-2026/
│   │   ├── sleyer-quitte-zyb/
│   │   ├── zyb-rejoint-lfl-spring-2026/
│   │   ├── wao-officiel-hiro-quitte/
│   │   ├── concours-maillot-zyb-2026/
│   │   ├── nisqy-confirme-saison-2/
│   │   ├── wao-rumeur-toplaner/
│   │   ├── bilan-lfl-invitational/
│   │   ├── bwipo-coach-24h/
│   │   ├── jezu-rejoint-zyb/
│   │   └── nisqy-fonde-zyb-esport/
│   ├── robots.txt
│   └── sitemap.xml
├── _site/                            # Output (genere, gitignore)
├── .eleventy.js                      # Config 11ty
└── package.json
```

## Layouts et front matter
- **base.njk** : title, description, navActive, canonical, ogTitle, ogDescription, ogUrl, ogType, twitterCard, schema
- **article.njk** (extends base) : articleTitle, breadcrumb, category, displayDate, related[{url, category, title, date}]
- **navActive** : "accueil" | "equipe" | "resultats" | "calendrier" | "maillot" | "a-propos" | "blog" | "contact" | ""

## Design system
- **Theme sombre** : fond `#0a0a0f`, cartes `#1a1a2e`
- **Accents** : or `#C89B3C`, cyan `#0AC8B9`
- **Victoires/defaites** : vert `#2dce89` / rouge `#E84057`
- **Typographie** : Orbitron (titres) + Inter (corps)

## Patterns
- **Nav/footer centralises** dans les partials (1 seul endroit a modifier)
- **Animations scroll** : Intersection Observer + `.fade-in` / `.visible`
- **Donnees globales** : `window.ZYB_DATA` dans main.js
- **Filtrage blog** : attributs `data-filter` / `data-category`

## SEO
- Schema.org JSON-LD (SportsTeam, NewsArticle, Product, Organization)
- Fonts self-hosted (pas de render-blocking Google Fonts)
- sitemap.xml + robots.txt
- Balises OG/Twitter Cards sur les pages cles
- Maillage interne dense vers /maillot/ et homepage

## Conventions
- Chemins d'assets absolus : `/assets/...`
- Articles blog : `src/blog/{slug}/index.njk` avec layout article.njk
- Langue : francais (`lang="fr"`)
- Front matter `displayDate` (pas `date` qui est reserve par 11ty)
