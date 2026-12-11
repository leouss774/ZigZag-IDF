# Fiche de préparation à la soutenance

Cette fiche résume les choix de conception à défendre pour l'assistant touristique multi-agents en Île-de-France. Elle s'appuie sur le [cahier des charges](../Cahier%20des%20charges%20%E2%80%93%20Assistant%20touristique%20multi-agents%20Île-de-France.pdf), le support [MAS — Chapitre 2 : Communication](../MAS_Chap2_Communication.pdf) et l'[architecture du dépôt](architecture.md).

> **État du projet :** il s'agit de la conception cible, pas de la preuve que tous les composants sont déjà opérationnels. Le dépôt contient un squelette et un `TripState` initial ; le graphe complet, ses agents, ses intégrations et la persistance Redis restent à implémenter et à valider.

## 1. Problème et périmètre

L'application joue le rôle d'un concierge touristique : elle apprend les goûts du voyageur, lui propose des activités à découvrir, puis construit et adapte une sortie réaliste selon les horaires, les déplacements, les contraintes et le contexte.

Le périmètre décrit couvre Paris et les sept autres départements d'Île-de-France. Le cahier des charges exclut notamment les séjours hors Île-de-France, les groupes de plus de six personnes et la réservation ou le paiement de billets. Il faut présenter ces limites comme des choix de périmètre, pas comme des capacités déjà offertes.

## 2. PEAS

| Élément | Définition pour le système |
|---|---|
| **P — Performance** | Pertinence des recommandations ; respect des contraintes strictes ; faisabilité de l'itinéraire et des horaires ; temps et déplacements raisonnables ; diversité des propositions ; retours et acceptation des cartes ; délai de réponse. Les métriques et leurs seuils restent à fixer et à mesurer. |
| **E — Environnement** | Voyageur ou groupe, activités et POI d'Île-de-France, horaires d'ouverture, transports, météo, événements et autres sources externes. Le monde réel évolue et les sources peuvent être incomplètes ou périmées. |
| **A — Actuateurs** | Poser les questions d'onboarding et de préparation ; afficher les cartes et leurs explications ; enregistrer un swipe ; proposer un itinéraire et des trajets ; signaler un changement et présenter un plan révisé. |
| **S — Capteurs** | Réponses au questionnaire, préférences, configuration du voyage, swipes et feedback ; données de POI, horaires, transport, météo et événements reçues de sources ou services intégrés. |

### Propriétés de l'environnement

| Propriété | Classification | Justification |
|---|---|---|
| Observabilité | Partielle | Le système ne connaît pas parfaitement les goûts, les conditions locales ni la fraîcheur de toutes les données. |
| Nombre d'agents | Multi-acteurs ; système logiciel multi-agents par conception | Les utilisateurs et les différents services ont des rôles distincts. Toutefois, une API, une base ou un POI ne devient pas un agent simplement parce que le système l'utilise. |
| Déterminisme | Non déterministe à l'échelle du système | Les données externes changent, l'utilisateur réagit et les sorties LLM peuvent varier. Les règles et le solveur peuvent néanmoins être déterministes pour des entrées données. |
| Temporalité | Séquentielle | Le questionnaire, les swipes, les propositions, le plan et les retours influencent les étapes suivantes. |
| Dynamique | Dynamique | Les horaires, la météo, les événements et les conditions de transport évoluent. |
| Nature | Mixte | Les choix d'activités sont discrets ; positions, durées et distances sont numériques et peuvent être continues. |

**Nuance à l'oral :** le fait que notre logiciel ait plusieurs agents ne suffit pas à qualifier automatiquement tout son environnement de système multi-agents. La classification dépend de la frontière de modélisation choisie et des entités considérées comme autonomes.

## 3. Types d'agents et rôle de chacun

La classification dépend de la tâche : il n'est pas nécessaire que chaque composant soit un agent LLM.

| Composant | Type de comportement retenu | Pourquoi |
|---|---|---|
| **Profiler** | À état interne, avec mise à jour par apprentissage | Construit et fait évoluer une représentation des traits et préférences. |
| **Trip Intake** | Orienté objectif et contexte | Recueille les informations nécessaires et complète la configuration de la sortie. |
| **Constraint Guardian** | Contrôle réactif fondé sur des règles | Vérifie les contraintes explicites ; ne doit pas confier leur respect à une formulation LLM seule. |
| **POI Discovery, Dining, Events, Transport, Context** | Agents spécialisés de recherche et d'enrichissement | Collectent des candidats ou des informations utiles à partir des entrées et des services externes. |
| **Ranking** | Orienté utilité | Arbitre entre affinité au profil, contraintes, intérêt, diversité et coût de déplacement. |
| **Feedback Learner** | Composant d'apprentissage | Adapte le profil à partir des swipes et retours ; cela n'implique pas de réentraîner le LLM. |
| **Itinerary Optimizer** | Planification par objectifs et utilité | Recherche un itinéraire de bonne qualité sous contraintes ; l'optimisation est confiée à un solveur déterministe, pas au LLM seul. |
| **Critic/Validator** | Vérification | Contrôle la cohérence du plan et le respect des règles avant de le présenter. |
| **Replanner** | À état interne, orienté objectif et utilité | Recalcule ou ajuste le plan si un changement de contexte ou une contrainte le rend inadapté. |
| **Card Composer et Narrator** | Génération de contenu encadrée | Expliquent les recommandations et racontent le plan à partir de données déjà sélectionnées et validées. |

Le **Supervisor** coordonne les étapes ; il n'est pas nécessaire d'en faire un agent omniscient qui prend toutes les décisions métier.

## 4. Architecture choisie

### Graphe d'orchestration contrôlé

La cible est une orchestration **LangGraph avec Supervisor, sous-graphes et état partagé typé** :

- Onboarding, configuration du voyage et découverte/swipes forment les parcours de personnalisation.
- Planning et Live forment les parcours de planification et de replanification.
- Les nœuds exécutent une tâche définie et mettent à jour l'état ; les arêtes conditionnelles choisissent l'étape suivante.
- Les recherches indépendantes peuvent être exécutées en parallèle lorsque les dépendances et la fusion de leurs résultats sont définies.
- Les schémas de `shared/` doivent fixer les données et formats échangés entre les composants.

Le `TripState` initial du dépôt est un squelette. Il doit être précisé (types de profil, configuration, POI, étapes, erreurs et règles de fusion) avant de servir de contrat complet.

### Architecture hybride : sens et limite

Le projet combine LLM pour l'interprétation et la rédaction, code déterministe pour les règles et optimisation, et intégrations externes pour les données. On peut appeler cela une architecture **hybride au sens de la combinaison de techniques**. Il ne faut pas la présenter comme une architecture hybride classique à couches réactives/BDI certifiées : cette organisation n'est pas implémentée par le simple fait d'utiliser LangGraph.

### Pourquoi ce choix ?

- Le graphe rend le flux, les branchements et les responsabilités explicites et testables.
- L'état partagé facilite la coordination des composants sans protocole réseau entre chaque nœud.
- Des agents spécialisés sont plus simples à faire évoluer et à tester qu'un agent unique qui ferait tout.
- Les règles et le solveur réduisent le risque qu'une réponse générée enfreigne les contraintes.
- Le Supervisor apporte un contrôle global sans imposer une négociation autonome entre tous les agents.

### Alternatives écartées

| Alternative | Pourquoi ne pas la retenir comme architecture principale |
|---|---|
| Agent réactif unique | Trop court-sighted pour personnaliser puis construire un itinéraire comportant plusieurs étapes et compromis. |
| LLM unique tout-puissant | Difficile à contrôler et tester ; ne garantit pas les horaires, les contraintes ni une optimisation correcte. |
| Agents entièrement décentralisés qui négocient | Ajoute des échanges, des erreurs de coordination et de l'observabilité à construire, sans besoin actuel de négociation autonome. |
| Planification purement déterministe | Fiable pour les règles et l'optimisation, mais insuffisante seule pour interpréter les préférences et produire des explications naturelles. |
| Architecture BDI complète | Les croyances, désirs, intentions et règles de révision explicites ne sont pas un besoin établi par le périmètre actuel. LangGraph ne fournit pas BDI automatiquement. |

## 5. Communication entre composants

Le chapitre 2 distingue les **messages directs** de la communication **indirecte par l'environnement**, notamment le tableau noir (*blackboard*). Pour ce projet, le choix principal est un **état partagé de type blackboard**, coordonné par le graphe.

### Exemple de circulation

1. **Trip Intake** écrit la date, le groupe, le budget et les contraintes dans l'état.
2. **Constraint Guardian** lit les contraintes ; les agents de découverte les utilisent pour rechercher des candidats.
3. **Ranking** ajoute un classement et les justifications factuelles aux candidats.
4. **Itinerary Optimizer** lit les candidats et contraintes pour produire un plan.
5. **Validator** contrôle le plan ; si nécessaire, le graphe dirige vers **Replanner**.
6. **Narrator** lit le plan validé pour le présenter à l'utilisateur.

Les agents ne se parlent donc pas librement : ils lisent et mettent à jour des champs convenus, et le Supervisor dirige le flux.

### Caractéristiques de cette communication

| Question de communication | Choix cible |
|---|---|
| **Destinataire** | Un nœud ou sous-graphe désigné par les transitions ; l'état peut aussi être lu par plusieurs étapes. |
| **Support** | État LangGraph structuré (`TripState`), avec contrats typés partagés ; pas un échange libre de prose entre agents. |
| **Persistance** | État de l'exécution pour l'orchestration ; checkpoints persistants à configurer si la reprise d'un graphe est nécessaire. Redis est envisagé pour cache/checkpoints, pas comme protocole de messagerie. |
| **Temps** | Transitions contrôlées par le graphe ; appels réseau aux fournisseurs gérés séparément avec délais et erreurs explicites. |
| **Fiabilité** | Une mise à jour de l'état ne garantit pas que les données externes soient exactes. Valider les résultats, gérer les erreurs et éviter qu'une contrainte stricte dépende d'un texte LLM. |
| **Portée** | Données accessibles aux nœuds autorisés dans le graphe, avec séparation logique par schéma et parcours. |
| **Coût** | Pas de conversation LLM supplémentaire pour chaque transfert ; les appels LLM et API restent les principaux coûts externes. |

Une transition LangGraph qui transmet l'état ressemble à un **transfert dirigé et contrôlé par l'orchestrateur**, mais ce n'est pas un message réseau entre agents autonomes ni un protocole ACL. Le modèle retenu est donc principalement indirect (blackboard), avec une coordination explicite par le graphe.

### Sémantique et protocoles

- Utiliser des structures typées et des identifiants stables pour transmettre les POI, horaires, contraintes et étapes.
- Définir les unités, fuseaux horaires, champs obligatoires, provenance et statut de validation pour éviter les interprétations divergentes.
- Le projet n'a pas besoin actuellement de performatifs ACL comme `request`, `agree` ou `inform` entre nœuds : l'appel d'un nœud et sa mise à jour d'état suffisent.
- Si des agents deviennent des services autonomes, définir un vrai contrat requête/réponse, erreurs, délais, authentification, version et mécanisme de découverte.
- **A2A** n'est donc pas nécessaire dans l'architecture actuelle ; il devient pertinent si des agents sont déployés indépendamment et doivent interopérer à travers le réseau.
- Les clients Places, météo et transport sont des adaptateurs vers des sources externes : ce ne sont pas les canaux de communication entre agents.

## 6. Organisation multi-agent : A + E + I + O

- **A — Agents :** agents de profil, découverte, classement, planification, validation et narration.
- **E — Environnement :** voyageur, POI, horaires, transports, météo, événements et fournisseurs de données.
- **I — Interactions :** état structuré partagé, transitions du graphe, appels d'outils et retours de l'utilisateur.
- **O — Organisation :** Supervisor central, sous-graphes par parcours et nœuds spécialisés.

Cette organisation centralisée est choisie parce que le parcours doit être cohérent et vérifiable. Elle est plus simple à contrôler, mais crée une dépendance au Supervisor et à la définition correcte de l'état partagé.

## 7. Critères d'évaluation à proposer

Les objectifs du cahier des charges peuvent être rendus mesurables avec des métriques telles que :

- taux de plans qui respectent toutes les contraintes strictes ;
- pertinence des recommandations évaluée par les swipes ou par des scénarios de test ;
- faisabilité des horaires et qualité des données sources ;
- durée et distance de déplacement dans les itinéraires ;
- diversité des recommandations et niveau de personnalisation ;
- latence, coût d'exécution et comportement en cas d'indisponibilité d'un fournisseur.

Les métriques doivent préciser leur définition, leur jeu de test et leur seuil cible ; ne pas annoncer un résultat sans mesure.

## 8. Limites et réponses aux questions difficiles

**« Pourquoi ne pas laisser les agents se coordonner librement ? »**  
Le besoin actuel est un workflow connu et testable, pas une négociation entre acteurs autonomes. Le graphe contrôle l'ordre et réduit les ambiguïtés.

**« L'état partagé n'est-il pas un point de couplage ? »**  
Oui. C'est pourquoi il doit rester un contrat minimal, typé et versionné, avec des champs possédés clairement et des règles de fusion explicites.

**« Pourquoi Redis ? »**  
Redis est une option pour le cache et/ou les checkpoints rapides. Il n'est ni la base de données durable des POI — rôle prévu pour PostgreSQL/PostGIS — ni le mécanisme de communication principal. Son intégration réelle reste à vérifier.

**« Comment empêcher une hallucination de créer un mauvais itinéraire ? »**  
Ancrer la génération dans les résultats des outils, vérifier les sorties structurées, appliquer les contraintes par du code déterministe et valider le plan avant de le raconter.

**« Quelle est la principale limite de cette architecture ? »**  
Elle dépend de données externes parfois incomplètes ou périmées ; elle ajoute aussi les coûts et la latence des appels LLM/API. Les erreurs de données doivent être visibles et les replans bornés.

## 9. Réponse synthétique à mémoriser

> « Notre environnement est partiellement observable, séquentiel et dynamique. Nous choisissons un graphe LangGraph centralisé avec des agents spécialisés, coordonnés par un Supervisor et un état partagé structuré de type blackboard. Les LLM aident à interpréter et expliquer, tandis que les règles et le solveur vérifient les contraintes et l'itinéraire. Ce choix facilite le contrôle et les tests ; ses limites sont la dépendance aux données externes, le coût des modèles et le couplage qu'il faut maîtriser dans l'état partagé. »
