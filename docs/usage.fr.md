# Utilisation

Kroup s'affiche dans la langue de votre système, s'il la connaît, sinon en anglais.

## Ouvrir un morceau { #open-a-song }

Kroup lit les formats WAV, FLAC, OGG, MP3 et AIFF. Les fichiers dont la fréquence d'échantillonnage
diffère sont convertis à celle du premier.

- **Ouvrir…** (++ctrl+o++) remplace le morceau. Déposer des fichiers fait la même chose.
- **Dossier…** (++ctrl+"Maj"+o++), ou déposer un dossier, liste les morceaux qu'il contient, sans
  regarder dans ses sous-dossiers.
- Quand vous ouvrez une seule piste, Kroup propose d'ajouter les autres du même morceau.
- **Ajouter…** ajoute des fichiers au morceau ouvert.
- **✕**, à côté du nom d'une piste, la retire du morceau, par exemple quand elle a été ajoutée par
  erreur. Son fichier n'est pas supprimé. La dernière piste ne peut pas être retirée : ouvrez plutôt
  un autre morceau.

Les morceaux sont reconnus d'après les noms de fichiers que donne Yaas : `Titre du morceau_bass.wav`
ou `Titre du morceau_(bass)_BS-Roformer-SW.wav`. Les pistes prennent alors le nom de l'instrument.
Les pistes faites par des modèles différents, ou dans des formats différents, sont listées comme des
morceaux séparés. Les autres fichiers peuvent quand même être ouverts ensemble.

Les deux fichiers mono qu'Ardour fait d'un fichier stéréo (`…%L.wav` et `…%R.wav`) sont lus comme
une seule piste stéréo.

Ce que Kroup cherche encore en arrière-plan, les temps, les parties et les paroles, est indiqué en bas
à droite des pistes jusqu'à ce que ce soit fini. Le morceau peut être joué pendant ce temps.

## Séparer les pistes d'un morceau { #split-a-song-into-tracks }

Avec seulement l'enregistrement d'un morceau, Kroup peut en faire les pistes avec
[Yaas](https://github.com/kleag/yaas), qui sépare les instruments. Yaas est facultatif : sans lui, tout
le reste fonctionne de la même façon. Pour l'utiliser d'ici,
[installez](https://kleag.github.io/yaas/installation/) Yaas 1.2 ou plus récent.

Quand l'enregistrement est déjà ouvert, choisissez **Séparer les pistes de ce morceau** dans le menu
**Projet**. Sinon, **Séparer un morceau…**, ou **Séparer les pistes d'un morceau…** dans le même menu,
demande un fichier audio ou vidéo.

Cela peut prendre plusieurs minutes, plus sans carte graphique, et la première fois Yaas
télécharge aussi son modèle. Pendant ce temps, le bas de la fenêtre montre les pistes qui remplacent
l'enregistrement, et vous pouvez continuer à jouer l'enregistrement ou un autre morceau : seule la progression est alors
affichée, sauf si la fenêtre est assez haute. Les pistes sont ensuite ouvertes,
ou, quand un morceau est déjà ouvert, une fois que vous cliquez sur **Ouvrir les pistes**.
Elles forment un nouveau morceau, sans les parties nommées sur l'enregistrement. **Annuler**, ou fermer Kroup, arrête la séparation.

Le dossier de sortie, `yaas_tracks` dans votre dossier personnel par défaut, et le modèle sont ceux des
réglages de Yaas. Si Kroup ne trouve pas Yaas, indiquez où il est dans les [réglages](#settings).

## Mixer les pistes { #mix-the-tracks }

++m++ et ++s++ rendent muette ou mettent en solo la piste sélectionnée, ++ctrl+"Haut"++ et
++ctrl+"Bas"++ changent son volume de 1 dB. ++"Haut"++ et ++"Bas"++, ou un clic, sélectionnent une piste.
Plusieurs pistes peuvent être en solo ; une piste muette reste silencieuse même en solo.

## Se déplacer dans le morceau { #move-along-the-song }

- ++"Espace"++ lance la lecture et la met en pause, ++"Début"++ l'arrête et revient au début, ++"Gauche"++ et
  ++"Droite"++ déplacent de 5 secondes. Cliquez sur la règle, ou faites glisser sur les pistes, pour
  vous déplacer.
- ++"Espace"++ peut aussi revenir au début de la partie en cours en mettant en pause : voir les
  [réglages](#settings).
- **Ctrl+molette** zoome autour du pointeur de la souris, ++ctrl+plus++ et ++ctrl+minus++ autour de
  la tête de lecture. **Maj+molette**, une molette horizontale ou la barre de défilement déplacent
  le long du morceau. **Tout** (++ctrl+0++) affiche tout le morceau.
- **Suivre** (++f++) tourne la page quand la tête de lecture sort de la vue.

## Changer la vitesse { #change-the-speed }

Le curseur à côté du temps change la vitesse, de 25 % à 125 %, à la même hauteur.

## Couper une partie { #cut-a-part }

Quand un enregistrement commence longtemps avant la musique, choisissez où le morceau commence
vraiment :

- mettez-y la tête de lecture et appuyez sur ++ctrl+"Début"++. Tout ce qui précède est coupé, et le
  morceau commence maintenant à 0:00 ;
- ou sélectionnez n'importe quelle partie, au début, au milieu ou à la fin, et appuyez sur
  ++"Suppr"++ pour la couper.

Le menu **Coupe**, sous **Projet**, fait la même chose. Il rétablit aussi tout ce qui a été coupé :
vos fichiers ne sont jamais modifiés. Le projet garde les coupes.

Les parties nommées et les temps corrigés restent avec la musique, mais ceux qui sont entièrement
dans ce qui est coupé sont supprimés, et ne reviennent pas quand il est rétabli.

## Lire une partie en boucle { #loop-a-part }

- Faites glisser sur la règle pour sélectionner une partie, puis faites glisser ses bords, là ou sur
  les pistes, pour les déplacer.
- ++l++ active et désactive la boucle : seule la sélection est jouée, ou tout le morceau quand rien
  n'est sélectionné. ++"Maj"+"Espace"++ lit la sélection une fois, et ++"Échap"++ l'efface.
- Les bords de la sélection, et des parties, sont attirés par les temps, ou par les mesures quand les
  temps sont trop proches les uns des autres pour être dessinés. ++g++, ou le bouton **Caler**, passe
  aux graduations de la règle, puis à rien. Maintenez ++"Maj"++ en faisant glisser pour placer un bord
  librement.

## Amener une partie à la bonne vitesse { #bring-a-part-up-to-speed }

Cliquez sur la vitesse, à côté de son curseur, pour ouvrir l'**entraîneur de vitesse**. Il joue la
boucle un peu plus vite tous les quelques tours :

- choisissez la première vitesse, la dernière, de combien accélérer à chaque fois, et après combien
  de tours : par défaut de 70 % à 100 %, par 5 % tous les 2 tours ;
- donnez les vitesses en pourcentages, ou en tempos (**BPM**) une fois les temps connus ;
- à la vitesse finale, continuez la boucle, ou arrêtez après autant de tours que pour les autres.

Mettez-le sur **Oui** : la sélection, ou tout le morceau, est lue en boucle à partir de la première
vitesse. Appuyez sur ++"Espace"++ pour lancer la lecture. La vitesse change exactement quand la boucle
recommence, décompte compris, et la suite est annoncée dans la barre : *Plus vite dans 2 tours*.

Mettre en pause ne perd pas les tours déjà joués, mais ++"Début"++ repart de la première vitesse. Quand
l'entraîneur s'arrête de lui-même, ou quand vous le désactivez, lui ou la boucle, la vitesse redevient
ce qu'elle était avant ; c'est aussi celle qu'enregistre le projet. Déplacer le curseur de vitesse
termine aussi l'entraînement. Désactivez l'entraîneur pour changer ses vitesses ou ses tours.

## Jouer en rythme { #play-in-rhythm }

### Temps et mesures { #beats-and-bars }

Ils sont trouvés en arrière-plan à l'ouverture d'un morceau, ce qui prend quelques secondes, ou plus
sur un ordinateur lent. Un projet les garde, une fois enregistré après qu'ils ont été trouvés : il
s'ouvre alors sans les chercher à nouveau. Ils sont dessinés sur les pistes quand il y a assez de place.

Le tempo à la tête de lecture est affiché à côté de la vitesse, qu'il suit. Cliquez dessus pour
corriger les temps : moitié ou double du tempo, premier temps de la mesure, petits décalages. Ou
battez ++t++ sur au moins 4 temps pendant la lecture : quand vous arrêtez, tous les temps suivent. Le
projet garde les temps corrigés.

++ctrl+"Gauche"++ et ++ctrl+"Droite"++ déplacent d'un temps, ++alt+"Gauche"++ et ++alt+"Droite"++ d'une mesure.
Avec ++"Maj"++ en plus, ils raccourcissent ou allongent la sélection. ++b++ sélectionne la mesure de
la tête de lecture, ou déplace les bords de la sélection aux mesures les plus proches.

Sous les pistes, assez grand pour être lu en jouant, le numéro de la mesure est suivi de ses temps,
où celui qu'on entend est mis en évidence. Ils comptent aussi pendant le décompte, sans numéro de
mesure.

### Métronome et décompte { #metronome-and-count-in }

Le bouton du métronome ouvre ce qui aide à jouer en rythme, surtout une fois les temps connus :

- un **métronome** (++k++) qui suit la vitesse, avec son propre volume, qui est aussi celui du
  décompte ;
- un **décompte** avant la lecture, pour avoir le temps de mettre les mains sur la guitare : une
  mesure par défaut, deux, ou aucune ; et avant chaque tour d'une boucle si on le souhaite. Tant que
  les temps ne sont pas connus, c'est un silence de 2 secondes par mesure ;
- la **pause sur un temps** ou une mesure : la lecture continue jusque-là, et reprend exactement là.
  Mettez encore en pause pour arrêter aussitôt ;
- la vitesse sous forme de **tempo**, en battements par minute à la tête de lecture.

## Nommer les parties { #name-the-parts }

++p++ nomme la partie sélectionnée : elle est alors affichée au-dessus des pistes, avec sa couleur et
ses notes. Cliquez sur une partie pour la sélectionner, prête à être lue en boucle. Faites-la glisser,
ou ses extrémités, pour la modifier : déplacer la sélection sur la règle ne le fait pas.
Double-cliquez dessus pour la modifier ou la supprimer.

### Parties suggérées { #suggested-parts }

Kroup suggère où peuvent commencer les parties du morceau, sur ses mesures, une fois qu'elles sont
connues. Les suggestions sont affichées en creux, avec le nom *Partie ?*, au-dessus des pistes. Ce ne
sont que des suppositions d'après le son : beaucoup sont justes, d'autres non, et certaines parties
manquent.

- Cliquez sur l'une d'elles pour la sélectionner et l'écouter.
- **✓**, ou un double-clic, la nomme : elle devient alors une partie comme les autres.
- Faites-la glisser pour déplacer son début à une autre mesure.
- **✕** l'ignore. Un clic droit propose la même chose, et de les ignorer toutes.

++"Maj"+p++, ou le menu **Projet**, les masque toutes ou les affiche à nouveau, même celles qui ont été
ignorées. Elles suivent les mesures quand vous corrigez les temps, et ne changent jamais les parties
que vous avez faites. Elles ne sont pas enregistrées dans le projet. Quand vous ouvrez un projet qui a
déjà des parties, appuyez sur ++"Maj"+p++ pour les voir.

## Lire les paroles { #read-the-lyrics }

Quand un morceau est ouvert, Kroup cherche ses paroles sur [LRCLIB](https://lrclib.net), une base
gratuite. Elles sont affichées au-dessus des pistes, là où elles sont chantées : cliquez sur une ligne
pour y aller. La ligne chantée, et la suivante, sont aussi affichées en plus grand en bas.

Cela marche mieux quand les fichiers portent le nom de l'artiste et le titre, comme
`Artiste - Titre_vocals.wav`. Des paroles ne sont prises que si ce sont celles d'un enregistrement de
même durée, à 3 secondes près, parce qu'un autre n'est pas chanté aux mêmes moments. Sinon, ou si elles
sont fausses, appuyez sur ++y++ pour en chercher d'autres et choisir.

Quand elles ne sont pas synchronisées, appuyez sur ++y++, ou cliquez sur **Paroles**, pour avancer ou
retarder toutes les lignes, ou pour mettre la première à la tête de lecture. **Retirer** n'affiche pas
de paroles pour ce morceau.

Le projet garde les paroles, qui ne sont alors plus téléchargées. Elles restent avec la musique quand
une partie est coupée, et reviennent quand elle est rétablie.

## Enregistrer un projet { #save-a-project }

++ctrl+s++ enregistre le projet : les pistes avec leur état muet ou solo et leur volume, la vitesse,
les parties, les coupes, les paroles et les temps, trouvés ou corrigés. **Ouvrir…** ouvre aussi les projets, et le
menu **Projet** liste les derniers. La boucle, le métronome, le décompte et l'entraîneur de vitesse ne
sont pas enregistrés.

Un projet est un fichier JSON, `Titre du morceau.kroup`. Il ne contient pas le son, seulement les
chemins des pistes, relatifs à lui : déplacez-les ensemble. Quand un fichier manque, Kroup demande où il
est, puis cherche les autres à partir de là. Un projet ouvert sans certains de ses fichiers s'en
souvient quand même. Kroup 0.1.0b1 ne peut pas ouvrir le projet d'un morceau qui a été coupé.

## La bibliothèque { #the-library }

++ctrl+l++ ouvre la bibliothèque : tous les morceaux qui ont été enregistrés comme projets, ou ouverts
à partir d'un projet. Cliquez sur un morceau pour l'ouvrir. Triez par nom, par étiquette ou par date de dernière utilisation (**Récents**). Un
morceau qui a été déplacé est signalé, et peut être localisé à nouveau. Retirer un morceau de la
bibliothèque ne supprime aucun fichier.

Un morceau peut avoir plusieurs étiquettes, comme son style et si vous le connaissez. Cliquez sur
**Étiquettes…**, ou sur celles qu'il a : tapez-en une nouvelle puis ++enter++, et cliquez sur celles qui
sont affichées pour les ajouter ou les retirer. **OK** garde les changements. Dans le tri par étiquette, un
morceau est affiché sous chacune des siennes.

## Réglages { #settings }

++ctrl+comma++, ou **Réglages…** dans le menu **Projet**, ouvre les réglages. Ils s'appliquent à tous
les morceaux.

**La sortie audio** est l'endroit où le son est joué. **Automatique** suit le choix du système. Si la
sortie choisie n'est pas connectée, Kroup le dit et joue sur celle du système. Ce que vous branchez est
trouvé à l'ouverture des réglages, mais sur certains systèmes seulement quand le morceau est en pause.

**En mettant en pause**, la lecture peut rester là, ou revenir au début de la partie en cours, ou du
morceau en dehors de toute partie nommée. Dans une boucle, elle ne revient pas avant la boucle.

**Les paroles** sont cherchées à l'ouverture d'un morceau, ou seulement quand vous le demandez. Pour
les trouver, le titre du morceau, tiré des noms de ses fichiers ou de son projet, est envoyé à
lrclib.net, avec la version de Kroup. Ce que vous tapez pour en chercher d'autres l'est aussi. Kroup
n'utilise le réseau pour rien d'autre.

**Yaas**, qui est facultatif, [sépare les pistes d'un morceau](#split-a-song-into-tracks). Kroup le
cherche là où il est habituellement installé ; **Localiser…** en choisit un autre.
