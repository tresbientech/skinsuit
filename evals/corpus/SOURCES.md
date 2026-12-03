# Sources of the corpus

Each file has text that people wrote before language models wrote prose.
`evals/run.py corpus` counts the hits of each family on these files. The
prefix of a file name is its language.

## English: Python Enhancement Proposals

The text comes from the `python/peps` repository at commit
`a88d63cf80f759b752b12edbf7e65c062832b891`. Each PEP states that it is in the
public domain. The conversion to plain text removed the header fields, the
code blocks, the directives, the link targets and the reference lists.

| File | PEP | Created |
|---|---|---|
| `en-pep-0008.txt` | [PEP 8: Style Guide for Python Code](https://peps.python.org/pep-0008/) | 05-Jul-2001 |
| `en-pep-0257.txt` | [PEP 257: Docstring Conventions](https://peps.python.org/pep-0257/) | 29-May-2001 |
| `en-pep-0287.txt` | [PEP 287: reStructuredText Docstring Format](https://peps.python.org/pep-0287/) | 25-Mar-2002 |
| `en-pep-0333.txt` | [PEP 333: Python Web Server Gateway Interface v1.0](https://peps.python.org/pep-0333/) | 07-Dec-2003 |
| `en-pep-0343.txt` | [PEP 343: The "with" Statement](https://peps.python.org/pep-0343/) | 13-May-2005 |
| `en-pep-0380.txt` | [PEP 380: Syntax for Delegating to a Subgenerator](https://peps.python.org/pep-0380/) | 13-Feb-2009 |
| `en-pep-0405.txt` | [PEP 405: Python Virtual Environments](https://peps.python.org/pep-0405/) | 13-Jun-2011 |
| `en-pep-0418.txt` | [PEP 418: Add monotonic time, performance counter, and process time functions](https://peps.python.org/pep-0418/) | 26-Mar-2012 |
| `en-pep-0435.txt` | [PEP 435: Adding an Enum type to the Python standard library](https://peps.python.org/pep-0435/) | 23-Feb-2013 |
| `en-pep-0453.txt` | [PEP 453: Explicit bootstrapping of pip in Python installations](https://peps.python.org/pep-0453/) | 10-Aug-2013 |
| `en-pep-0492.txt` | [PEP 492: Coroutines with async and await syntax](https://peps.python.org/pep-0492/) | 09-Apr-2015 |
| `en-pep-0518.txt` | [PEP 518: Specifying Minimum Build System Requirements for Python Projects](https://peps.python.org/pep-0518/) | 10-May-2016 |
| `en-pep-0572.txt` | [PEP 572: Assignment Expressions](https://peps.python.org/pep-0572/) | 28-Feb-2018 |

## French: Wikipedia

Each file has the paragraphs of one revision of a French Wikipedia article, from
before 2022. The text is under the license CC BY-SA 3.0
(https://creativecommons.org/licenses/by-sa/3.0/). Its authors are listed in
the history of each article. Only the `<p>` paragraphs of the rendered
revision are kept, without the reference marks and formulas.

| File | Article | Revision | Date |
|---|---|---|---|
| `fr-systeme-d-exploitation.txt` | Système d'exploitation | [189397424](https://fr.wikipedia.org/w/index.php?oldid=189397424) | 2021-12-31 |
| `fr-linux.txt` | Linux | [189398530](https://fr.wikipedia.org/w/index.php?oldid=189398530) | 2021-12-31 |
| `fr-base-de-donnees.txt` | Base de données | [187650221](https://fr.wikipedia.org/w/index.php?oldid=187650221) | 2021-11-02 |
| `fr-cryptographie.txt` | Cryptographie | [189168814](https://fr.wikipedia.org/w/index.php?oldid=189168814) | 2021-12-23 |
| `fr-algorithme.txt` | Algorithme | [188031958](https://fr.wikipedia.org/w/index.php?oldid=188031958) | 2021-11-15 |

## English and French: European Commission press releases

License: CC BY 4.0 (https://creativecommons.org/licenses/by/4.0/), under the
reuse policy of the Commission (Decision 2011/833/EU). Credit: "© European
Union". A script fetched each release as HTML from the API of the Commission.
The script saves the `<p>` paragraphs of the release and leaves out the title, the
subtitle, lists, tables and the contact block.

Selection: the releases `IP/21/1`, `IP/21/2`, `IP/21/3` and so on, in order.
A number counts when the API returns a human-written version in both English
and French. A number without a document, or with a version in only one of the
two languages, is skipped. The run stopped at `IP/21/62`. Both languages then
had 8,000 words. The same releases are in both languages.

### English

| File | Title | Date |
|---|---|---|
| `en-ec-ip-21-3.txt` | [European Commission authorises second safe and effective vaccine against COVID-19](https://ec.europa.eu/commission/presscorner/detail/en/ip_21_3) | 2021-01-06 |
| `en-ec-ip-21-7.txt` | [State aid: Commission approves €1.25 billion German measure to recapitalise TUI](https://ec.europa.eu/commission/presscorner/detail/en/ip_21_7) | 2021-01-04 |
| `en-ec-ip-21-8.txt` | [Coronavirus response and recovery: EU support for regions to work together in innovative pilot projects](https://ec.europa.eu/commission/presscorner/detail/en/ip_21_8) | 2021-01-07 |
| `en-ec-ip-21-9.txt` | [Commission proposes to purchase up to 300 million additional doses of BioNTech-Pfizer vaccine](https://ec.europa.eu/commission/presscorner/detail/en/ip_21_9) | 2021-01-08 |
| `en-ec-ip-21-22.txt` | [European Citizens' Initiative: Commission decides to register an initiative for ‘a ban on biometric mass surveillance practices'](https://ec.europa.eu/commission/presscorner/detail/en/ip_21_22) | 2021-01-07 |
| `en-ec-ip-21-24.txt` | [EIB Group and BNP Paribas launch new securitisation operation to support French companies facing the consequences of the COVID-19 crisis](https://ec.europa.eu/commission/presscorner/detail/en/ip_21_24) | 2021-01-07 |
| `en-ec-ip-21-45.txt` | [Coronavirus: rescEU medical stockpile expands in four Member States](https://ec.europa.eu/commission/presscorner/detail/en/ip_21_45) | 2021-01-11 |
| `en-ec-ip-21-49.txt` | [State aid: Commission approves €202 million Croatian scheme to support companies in the tourism and sports sectors in the context of coronavirus outbreak](https://ec.europa.eu/commission/presscorner/detail/en/ip_21_49) | 2021-01-11 |
| `en-ec-ip-21-50.txt` | [COVID-19: Commission supports blood services to increase COVID-19 convalescent plasma collection](https://ec.europa.eu/commission/presscorner/detail/en/ip_21_50) | 2021-01-11 |
| `en-ec-ip-21-51.txt` | [Coronavirus: Commission concludes exploratory talks with Valneva to secure a new potential vaccine](https://ec.europa.eu/commission/presscorner/detail/en/ip_21_51) | 2021-01-12 |
| `en-ec-ip-21-62.txt` | [EIB helps Livie accelerate affordable housing construction in France](https://ec.europa.eu/commission/presscorner/detail/en/ip_21_62) | 2021-01-11 |

### French

| File | Title | Date |
|---|---|---|
| `fr-ec-ip-21-3.txt` | [La Commission européenne autorise un deuxième vaccin sûr et efficace contre la COVID-19](https://ec.europa.eu/commission/presscorner/detail/fr/ip_21_3) | 2021-01-06 |
| `fr-ec-ip-21-7.txt` | [Aides d'État: la Commission autorise une mesure allemande de 1,25 milliard d'euros destinée à recapitaliser TUI](https://ec.europa.eu/commission/presscorner/detail/fr/ip_21_7) | 2021-01-04 |
| `fr-ec-ip-21-8.txt` | [Coronavirus - réaction et relance: soutien de l'Union européenne en faveur des régions qui collaborent dans le cadre de projets pilotes innovants](https://ec.europa.eu/commission/presscorner/detail/fr/ip_21_8) | 2021-01-07 |
| `fr-ec-ip-21-9.txt` | [La Commission propose d'acheter jusqu'à 300 millions de doses supplémentaires du vaccin produit par BioNTech et Pfizer](https://ec.europa.eu/commission/presscorner/detail/fr/ip_21_9) | 2021-01-08 |
| `fr-ec-ip-21-22.txt` | [Initiative citoyenne européenne: la Commission décide d'enregistrer une initiative en vue d'«une interdiction des pratiques de surveillance biométrique de masse»](https://ec.europa.eu/commission/presscorner/detail/fr/ip_21_22) | 2021-01-07 |
| `fr-ec-ip-21-24.txt` | [Le Groupe BEI et BNP Paribas lancent une nouvelle opération de titrisation pour soutenir les entreprises françaises face aux conséquences de la crise du Covid 19](https://ec.europa.eu/commission/presscorner/detail/fr/ip_21_24) | 2021-01-07 |
| `fr-ec-ip-21-45.txt` | [Coronavirus: La réserve rescEU de matériel médical s'étend à quatre États membres](https://ec.europa.eu/commission/presscorner/detail/fr/ip_21_45) | 2021-01-11 |
| `fr-ec-ip-21-49.txt` | [Aides d'État: La Commission autorise un régime croate d'un montant de 202 millions d'€ visant à soutenir les entreprises des secteurs du tourisme et du sport touchées par la pandémie de COVID-19](https://ec.europa.eu/commission/presscorner/detail/fr/ip_21_49) | 2021-01-11 |
| `fr-ec-ip-21-50.txt` | [COVID-19: La Commission soutient les services de transfusion sanguine afin d'accroître la collecte de plasma de convalescents de la COVID-19](https://ec.europa.eu/commission/presscorner/detail/fr/ip_21_50) | 2021-01-11 |
| `fr-ec-ip-21-51.txt` | [Coronavirus: la Commission conclut des discussions préliminaires avec Valneva en vue de se procurer un nouveau vaccin potentiel](https://ec.europa.eu/commission/presscorner/detail/fr/ip_21_51) | 2021-01-12 |
| `fr-ec-ip-21-62.txt` | [La BEI soutient la société LIVIE pour accélérer la construction de logements intermédiaires en France](https://ec.europa.eu/commission/presscorner/detail/fr/ip_21_62) | 2021-01-11 |

## English and French: Global Voices

License: CC BY 3.0 (https://creativecommons.org/licenses/by/3.0/). Credit:
the author, and the translator when there is one, are in the heading of each
file and on the page of the post. A script read the `<p>` paragraphs of each
post through the REST API of its edition. It leaves out the title, the
captions, the byline, lists and the footer.

Selection: the posts of the daily archive pages, from 2021-01-01 on. The order
is the date, then the post id, with the pagination of each day. A post is skipped when its
text marks it as a partner story or when it is under another license. The run
stopped on 2021-01-05 for English and on 2021-01-04 for French. Each edition
then had 8,000 words. Two posts were skipped. The English post 725968 is a
partner story that HKFP published through a content partnership. The French post 260068 is a republication
of OC Media with its permission. No post of the selection was under another
license. Days without a page, such as 2021-01-04 in English, have no posts.

### English

| File | Title | Date |
|---|---|---|
| `en-globalvoices-723072.txt` | [Despite attacks and threats, a Brazilian priest distributes aid to São Paulo's growing homeless population](https://globalvoices.org/2021/01/02/despite-attacks-and-threats-a-brazilian-priest-distributes-aid-to-sao-paulos-growing-homeless-population/) | 2021-01-02 |
| `en-globalvoices-725346.txt` | [Anti-rights Wiki: An investigation into the conservative lobby in Latin America](https://globalvoices.org/2021/01/03/anti-rights-wiki-an-investigation-into-the-conservative-lobby-in-latin-america/) | 2021-01-03 |
| `en-globalvoices-725738.txt` | [2020: The year of feminist struggles and political resistance in Latin America](https://globalvoices.org/2021/01/03/2020-the-year-of-feminist-struggles-and-political-resistance-in-latin-america/) | 2021-01-03 |
| `en-globalvoices-725828.txt` | [Hong Kong pro-establishment camp uneasy about leadership takeover by newcomers](https://globalvoices.org/2021/01/03/hong-kong-pro-establishment-camp-uneasy-about-leadership-takeover-by-newcomers/) | 2021-01-03 |
| `en-globalvoices-725997.txt` | [The favorite dishes of Nepali chef Santosh Shah](https://globalvoices.org/2021/01/05/the-favorite-dishes-of-nepali-chef-santosh-shah/) | 2021-01-05 |
| `en-globalvoices-726107.txt` | [Singapore livestreams Parliament session for the first time but prohibits use for ‘satire, ridicule, or denigration’](https://globalvoices.org/2021/01/05/singapore-livestreams-parliament-session-for-the-first-time-but-prohibits-use-for-satire-ridicule-or-denigration/) | 2021-01-05 |
| `en-globalvoices-726121.txt` | [‘Caribbean super salesman,’ Jamaican tourism mogul ‘Butch’ Stewart, dies at 79](https://globalvoices.org/2021/01/05/caribbean-super-salesman-jamaican-tourism-mogul-butch-stewart-dies-at-79/) | 2021-01-05 |

### French

| File | Title | Date |
|---|---|---|
| `fr-globalvoices-259820.txt` | [COVID-19 : au Népal, les amoureux de la littérature s’accordent un moment de répit en célébrant Dashain avec de nouveaux livres](https://fr.globalvoices.org/2021/01/02/259820/) | 2021-01-02 |
| `fr-globalvoices-260297.txt` | [La poésie suffira-t-elle à convaincre les Tchèques de se faire vacciner contre le COVID-19 ?](https://fr.globalvoices.org/2021/01/02/260297/) | 2021-01-02 |
| `fr-globalvoices-260314.txt` | [Une nouvelle taxe sur les appareils mobiles menace l'inclusion numérique en République démocratique du Congo](https://fr.globalvoices.org/2021/01/02/260314/) | 2021-01-02 |
| `fr-globalvoices-260225.txt` | [Du COVID-19 à la littérature caribéenne, voici à quoi ressemblait la région en 2020](https://fr.globalvoices.org/2021/01/03/260225/) | 2021-01-03 |
| `fr-globalvoices-259959.txt` | [Les Russes confinés fêtent le Jour de la Victoire en ligne](https://fr.globalvoices.org/2021/01/04/259959/) | 2021-01-04 |
| `fr-globalvoices-260325.txt` | [L'Argentine termine 2020 sur un vote historique : la légalisation de l'avortement](https://fr.globalvoices.org/2021/01/04/260325/) | 2021-01-04 |
| `fr-globalvoices-260355.txt` | [Arabie Saoudite : une activiste emblématique condamnée à une peine de prison, suscitant de vives réactions à l'international](https://fr.globalvoices.org/2021/01/04/260355/) | 2021-01-04 |

## English and French: The Document Foundation blogs

License: CC BY-SA 3.0 (https://creativecommons.org/licenses/by-sa/3.0/),
stated in the footer of each post of `blog.documentfoundation.org` and
`fr.blog.documentfoundation.org`. Credit: The Document Foundation and the
author of the post, in the heading of each file. A script read the `<p>`
paragraphs of each post through the REST API. It leaves out the title, the
captions, lists, the byline and the footer.

Selection: the posts of 2021 with LibreOffice and a version number in the
title, by date. English reached 8,000 words in 2021. French had 3 such posts
in 2021, so the fallback years applied: 2020 and then 2019, each by date. The
French blog starts in November 2019 and has 2 such posts in 2019. French reached
8,179 words with the last post of the fallback.

### English

| File | Title | Date |
|---|---|---|
| `en-tdf-2021-01-05-czech-translation-of-libreoffice-calc-guide-6-4.txt` | [Czech translation of LibreOffice Calc Guide 6.4](https://blog.documentfoundation.org/blog/2021/01/05/czech-translation-of-libreoffice-calc-guide-6-4/) | 2021-01-05 |
| `en-tdf-2021-02-03-libreoffice-7-1-community.txt` | [LibreOffice 7.1 Community released by The Document Foundation](https://blog.documentfoundation.org/blog/2021/02/03/libreoffice-7-1-community/) | 2021-02-03 |
| `en-tdf-2021-02-23-getting-started-with-libreoffice-7-0-guide-just-arrived.txt` | [Getting Started with LibreOffice 7.0 Guide Just Arrived!](https://blog.documentfoundation.org/blog/2021/02/23/getting-started-with-libreoffice-7-0-guide-just-arrived/) | 2021-02-23 |
| `en-tdf-2021-03-04-libreoffice-711.txt` | [LibreOffice 7.1.1 Community available for download](https://blog.documentfoundation.org/blog/2021/03/04/libreoffice-711/) | 2021-03-04 |
| `en-tdf-2021-03-12-libreoffice-705.txt` | [LibreOffice 7.0.5 has been released](https://blog.documentfoundation.org/blog/2021/03/12/libreoffice-705/) | 2021-03-12 |
| `en-tdf-2021-04-01-libreoffice-712.txt` | [LibreOffice 7.1.2 Community available for download](https://blog.documentfoundation.org/blog/2021/04/01/libreoffice-712/) | 2021-04-01 |
| `en-tdf-2021-04-02-the-brazilian-community-launches-the-libreoffice-7-0-getting-started-guide-in-portuguese.txt` | [The Brazilian Community launches the LibreOffice 7.0 Getting Started Guide in Portuguese](https://blog.documentfoundation.org/blog/2021/04/02/the-brazilian-community-launches-the-libreoffice-7-0-getting-started-guide-in-portuguese/) | 2021-04-02 |
| `en-tdf-2021-05-06-libreoffice-7-1-3.txt` | [LibreOffice 7.1.3 Community available for download](https://blog.documentfoundation.org/blog/2021/05/06/libreoffice-7-1-3/) | 2021-05-06 |
| `en-tdf-2021-05-13-libreoffice-706.txt` | [LibreOffice 7.0.6 has been released](https://blog.documentfoundation.org/blog/2021/05/13/libreoffice-706/) | 2021-05-13 |
| `en-tdf-2021-05-21-the-calc-guide-7-1-is-there.txt` | [The LibreOffice Calc Guide 7.1 is Here!](https://blog.documentfoundation.org/blog/2021/05/21/the-calc-guide-7-1-is-there/) | 2021-05-21 |
| `en-tdf-2021-06-10-libreoffice-7-1-4.txt` | [LibreOffice 7.1.4 Community available for download](https://blog.documentfoundation.org/blog/2021/06/10/libreoffice-7-1-4/) | 2021-06-10 |
| `en-tdf-2021-07-01-announcing-the-libreoffice-getting-started-guide-7-1.txt` | [Announcing the LibreOffice Getting Started Guide 7.1](https://blog.documentfoundation.org/blog/2021/07/01/announcing-the-libreoffice-getting-started-guide-7-1/) | 2021-07-01 |
| `en-tdf-2021-07-14-coming-up-on-july-19-bug-hunting-session-for-libreoffice-7-2-rc1.txt` | [Coming up on July 19: Bug Hunting Session for LibreOffice 7.2 RC1](https://blog.documentfoundation.org/blog/2021/07/14/coming-up-on-july-19-bug-hunting-session-for-libreoffice-7-2-rc1/) | 2021-07-14 |
| `en-tdf-2021-07-22-libreoffice-7-1-5-community.txt` | [Announcement of LibreOffice 7.1.5 Community](https://blog.documentfoundation.org/blog/2021/07/22/libreoffice-7-1-5-community/) | 2021-07-22 |
| `en-tdf-2021-08-19-libreoffice-7-2-community.txt` | [LibreOffice 7.2 Community is strong on interoperability](https://blog.documentfoundation.org/blog/2021/08/19/libreoffice-7-2-community/) | 2021-08-19 |
| `en-tdf-2021-08-26-libreoffice-7-2-a-week-in-stats.txt` | [LibreOffice 7.2: A week in stats](https://blog.documentfoundation.org/blog/2021/08/26/libreoffice-7-2-a-week-in-stats/) | 2021-08-26 |
| `en-tdf-2021-08-30-lo72-media-coverage.txt` | [LibreOffice 7.2 Media Coverage](https://blog.documentfoundation.org/blog/2021/08/30/lo72-media-coverage/) | 2021-08-30 |
| `en-tdf-2021-09-09-libreoffice-7-1-6-community.txt` | [Announcement of LibreOffice 7.1.6 Community](https://blog.documentfoundation.org/blog/2021/09/09/libreoffice-7-1-6-community/) | 2021-09-09 |
| `en-tdf-2021-09-09-libreoffice-getting-started-guide-7-2.txt` | [LibreOffice Getting Started Guide 7.2](https://blog.documentfoundation.org/blog/2021/09/09/libreoffice-getting-started-guide-7-2/) | 2021-09-09 |
| `en-tdf-2021-09-16-libreoffice-7-2-1-community.txt` | [LibreOffice 7.2.1 Community available for download](https://blog.documentfoundation.org/blog/2021/09/16/libreoffice-7-2-1-community/) | 2021-09-16 |
| `en-tdf-2021-10-14-libreoffice-7-2-2-community.txt` | [The Document Foundation announces LibreOffice 7.2.2 Community](https://blog.documentfoundation.org/blog/2021/10/14/libreoffice-7-2-2-community/) | 2021-10-14 |

### French

| File | Title | Date |
|---|---|---|
| `fr-tdf-2021-02-07-libreoffice-7-1-community-mis-a-disposition-par-the-document-foundation.txt` | [LibreOffice 7.1 Community mis à disposition par The Document Foundation](https://fr.blog.documentfoundation.org/2021/02/07/libreoffice-7-1-community-mis-a-disposition-par-the-document-foundation/) | 2021-02-07 |
| `fr-tdf-2021-08-25-libreoffice-7-2-community-linteroperabilite-est-sa-force.txt` | [LibreOffice 7.2 Community : l’interopérabilité est sa force](https://fr.blog.documentfoundation.org/2021/08/25/libreoffice-7-2-community-linteroperabilite-est-sa-force/) | 2021-08-25 |
| `fr-tdf-2021-12-06-libreoffice-7-2-4-community-et-libreoffice-7-1-8-community-disponibles-plus-tot-que-prevu-pour-fournir-un-important-correctif-de-securite.txt` | [LibreOffice 7.2.4 Community et LibreOffice 7.1.8 Community disponibles plus tôt que prévu pour fournir un important correctif de sécurité](https://fr.blog.documentfoundation.org/2021/12/06/libreoffice-7-2-4-community-et-libreoffice-7-1-8-community-disponibles-plus-tot-que-prevu-pour-fournir-un-important-correctif-de-securite/) | 2021-12-06 |
| `fr-tdf-2020-01-29-libreoffice-6-4-est-disponible.txt` | [LibreOffice 6.4 est disponible !](https://fr.blog.documentfoundation.org/2020/01/29/libreoffice-6-4-est-disponible/) | 2020-01-29 |
| `fr-tdf-2020-03-19-libreoffice-6-4-2-est-disponible.txt` | [LibreOffice 6.4.2 est disponible !](https://fr.blog.documentfoundation.org/2020/03/19/libreoffice-6-4-2-est-disponible/) | 2020-03-19 |
| `fr-tdf-2020-04-17-libreoffice-6-4-3-est-disponible.txt` | [LibreOffice 6.4.3 est disponible !](https://fr.blog.documentfoundation.org/2020/04/17/libreoffice-6-4-3-est-disponible/) | 2020-04-17 |
| `fr-tdf-2020-04-30-libreoffice-6-3-6-est-disponible.txt` | [LibreOffice 6.3.6 est disponible pour téléchargement](https://fr.blog.documentfoundation.org/2020/04/30/libreoffice-6-3-6-est-disponible/) | 2020-04-30 |
| `fr-tdf-2020-05-09-participez-a-la-1ere-chasse-aux-bugs-pour-libreoffice-7-0.txt` | [Participez à la 1ère chasse aux bugs pour LibreOffice 7.0 !](https://fr.blog.documentfoundation.org/2020/05/09/participez-a-la-1ere-chasse-aux-bugs-pour-libreoffice-7-0/) | 2020-05-09 |
| `fr-tdf-2020-05-30-libreoffice-6-4-4-est-disponible.txt` | [LibreOffice 6.4.4 est disponible](https://fr.blog.documentfoundation.org/2020/05/30/libreoffice-6-4-4-est-disponible/) | 2020-05-30 |
| `fr-tdf-2020-07-13-libreoffice-6-4-5-est-disponible.txt` | [LibreOffice 6.4.5 est disponible](https://fr.blog.documentfoundation.org/2020/07/13/libreoffice-6-4-5-est-disponible/) | 2020-07-13 |
| `fr-tdf-2020-08-05-annonce-de-libreoffice-7-0.txt` | [Annonce de LibreOffice 7.0](https://fr.blog.documentfoundation.org/2020/08/05/annonce-de-libreoffice-7-0/) | 2020-08-05 |
| `fr-tdf-2020-08-17-libreoffice-6-4-6-est-disponible.txt` | [LibreOffice 6.4.6 est disponible](https://fr.blog.documentfoundation.org/2020/08/17/libreoffice-6-4-6-est-disponible/) | 2020-08-17 |
| `fr-tdf-2019-11-13-libreoffice-6-3-arrive-sur-ubuntu-18-04.txt` | [LibreOffice 6.3 arrive sur Ubuntu 18.04 LTS !](https://fr.blog.documentfoundation.org/2019/11/13/libreoffice-6-3-arrive-sur-ubuntu-18-04/) | 2019-11-13 |
| `fr-tdf-2019-12-12-libreoffice-6-3-4-est-disponible.txt` | [LibreOffice 6.3.4 est disponible !](https://fr.blog.documentfoundation.org/2019/12/12/libreoffice-6-3-4-est-disponible/) | 2019-12-12 |
