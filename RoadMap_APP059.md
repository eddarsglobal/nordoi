# NORDOI APP-059 — Permanent Authenticated Admission Contradiction Journal

Candidat de recherche, 1 décembre 2026. Parent exact APP-058 `60a67f7f42193526b940209ed34211ec90e4062a`, PR #211, C20 22/22 SUCCESS, 5288 tests et 32 assertions. Décision : https://github.com/eddarsglobal/nordoi/pull/211#issuecomment-7316114903

## Contrat de développement
Réutiliser le vérificateur APP-057 et les primitives APP-058 sans modifier les sources historiques. Examiner le modèle APP-049 pour l'identité déterministe et la publication exclusive. Journal séparé du registre APP-058, lié au contexte exact, à la première décision vérifiée et aux deux ensembles complets de preuves. N'admettre que des déclarations distinctes authentifiées sous le même contexte et la même clé destinataire épinglée. Une répétition identique n'est pas une contradiction. Exiger une empreinte de la première décision fournie par une source de confiance ; ne pas la déduire d'un registre possiblement substitué.

Publication sans écrasement par identifiant de contradiction déterministe ; marqueur permanent avant écriture ; entrée incomplète bloquée sans nettoyage ni reprise automatique. Préserver la décision initiale, y compris lors de refus ou d'interruption. Audit détaché en lecture seule : rejeu cryptographique des deux jeux de preuves, contrôle des empreintes, du contexte, de l'identité et du reçu final ; refus des membres manquants, supplémentaires ou altérés. Ne pas traiter une preuve de contradiction signée comme preuve de fraude sémantique.

## Critères d'admission à implémenter et tester
- Première décision intacte ; contradiction authentifiée conservée ; candidat identique refusé.
- Signature, clé, contexte ou empreinte externe invalide : refus sans publication.
- Identité déterministe, publication exclusive, refus d'écrasement et des entrées incomplètes ; audit sans mutation.
- Concurrence dans un registre local stable partagé par processus coopérants ; détection des substitutions et des modifications observables pendant l'audit.
- Régression des 1322 tests APP-058 par OS ; 12 nouveaux tests et 8 assertions par OS : 1334 tests par OS, 5336 tests et 32 assertions attendus, 61 suites.
- Qualification Linux, macOS Intel, macOS Apple Silicon et Windows ; neuf contrôles machine Bureau, Rust Test Gate et E8. Aucun résultat anticipé.

## Limites et gouvernance
Aucune preuve de complétude historique, d'anti-rejeu distribué, de durabilité physique, d'antirollback global ou d'état distant. Aucune autorité d'exécution ou d'admission native. Aucun changement de la RoadMap centrale ou des sources historiques.
APP059_IMPLEMENTATION=CANDIDATE_UNQUALIFIED
APP059_C20=PENDING
APP059_FORMAL_BUREAU_CERTIFICATION=NOT_CERTIFIED
R6F=IN_PROGRESS_UNCERTIFIED
R6G=LOCKED_BY_SEQUENCE
NATIVE_ADMISSION_GATES=12_UNMET
PRODUCTION=NOT_AUTHORIZED
MERGE=NONE
