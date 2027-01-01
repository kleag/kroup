# Nouveautés

## Prochaine version

- un projet garde les temps qui ont été trouvés, pour s'ouvrir sans les chercher à nouveau. Ceux
  enregistrés avec une version précédente doivent l'être une fois de plus.

## 0.7.0

- un morceau peut avoir plusieurs étiquettes, et chacune peut être retirée. Triée par étiquette, la
  bibliothèque le montre sous chacune d'elles. Kroup 0.6.2 et les versions précédentes ne peuvent plus lire
  la bibliothèque dès qu'un morceau a plusieurs étiquettes ;
- un message indique ce qui est encore recherché en arrière-plan à l'ouverture d'un morceau : les temps,
  les parties et les paroles ;
- sur Linux, le nom proposé pour enregistrer un morceau n'est plus celui du morceau enregistré avant.

## 0.6.2

- la **sortie audio** se choisit dans les réglages ;
- sur Linux, Kroup dit quand le paquet `pipewire-alsa` manque, au lieu de jouer peut-être là où
  personne ne l'entend ;
- Kroup ne se fige plus quand Yaas se termine très vite.

## 0.6.1

- **Séparer les pistes de ce morceau**, dans le menu **Projet**, sépare l'enregistrement qui est ouvert.

## 0.6.0

- **Séparer un morceau…** fait les pistes d'un morceau à partir de son enregistrement avec Yaas 1.2 ou plus récent,
  s'il est installé, et les montre pendant qu'elles sont séparées.

## 0.5.0

- **Donner votre avis…**, dans le menu **Projet**, ouvre les discussions sur Kroup.

## 0.4.0

- l'interface et la documentation en français. L'interface suit la langue du système.

## 0.3.0

- des applications pour Windows et pour les Mac avec une puce Apple ;
- les raccourcis sont affichés avec les touches d'un Mac sur macOS, où la touche Retour arrière coupe
  aussi la sélection ;
- une piste ajoutée par erreur peut être retirée du morceau ;
- la mesure et le temps joués sont affichés sous les pistes, y compris pendant le décompte.

## 0.2.0

- un morceau peut commencer plus tard que ses fichiers, et n'importe quelle partie peut en être
  coupée, sans les modifier ;
- une mesure est décomptée avant la lecture, par défaut, ou 2 secondes de silence sans les temps ;
- les débuts des parties sont suggérés, à nommer, déplacer ou ignorer ;
- une page de réglages, où la pause peut revenir au début de la partie ;
- un entraîneur de vitesse, qui joue une boucle un peu plus vite tous les quelques tours ;
- le métronome ne bat plus le temps juste avant une boucle quand elle recommence ;
- les paroles, téléchargées de LRCLIB et affichées au moment où elles sont chantées.

## 0.1.0b1

Première version bêta, pour Linux sur PC et Raspberry Pi 4 et 5 :

- les pistes d'un morceau jouées ensemble, avec muet, solo et volume ;
- une vitesse de 25 % à 125 % à la même hauteur ;
- les formes d'onde, le zoom, et une sélection à lire en boucle ;
- les temps et les mesures trouvés automatiquement, avec un métronome, un décompte et des pauses en
  rythme ;
- des parties nommées, des projets et une bibliothèque de morceaux.
