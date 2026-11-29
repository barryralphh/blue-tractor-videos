"""Original Russian kids' rhymes about a friendly blue tractor (not taken from any cartoon)."""


def L(text, speaker="xenia", bars=2, **kw):
    d = dict(text=text, speaker=speaker, bars=bars)
    d.update(kw)
    return d


CHORUS = [
    "Тарахтит, гудит мотор,",
    "Синий трактор едет в двор!",
    "Тра-та-та, тра-та-та,",
    "Вот какая красота!",
]


def chorus(sky, props=()):
    return [L(t, chorus=True, sky=sky, props=list(props), rain=1.0, mouth=True) for t in CHORUS]


def verse(texts, sky, props=(), field=0.0):
    return [L(t, sky=sky, props=list(props), field=field, mouth=True) for t in texts]


V1 = ["Утром солнышко встаёт,", "Синий трактор в путь идёт.",
      "Колёса круглые, большие,", "Фары яркие, живые."]
V2 = ["Говорит корова: Му!", "Подвези меня в избу!",
      "Овечки блеют: Бе-бе-бе,", "Мы поедем все к реке!"]
V3 = ["Едет трактор по полям,", "Помогает здесь и там!",
      "Землю вспашет, зёрна сеет,", "Всё растёт и зеленеет!"]
V4 = ["Вечер близко, день прошёл,", "Трактор к дому подошёл.",
      "Звёзды зажигаются,", "Все друзья прощаются."]
OUTRO = ["Спокойной ночи, добрый друг!", "Завтра снова выйдем в луг!"]

FRIENDS = ["cow", "sheep", "duck"]

song = {
    "title": "Синий трактор",
    "subtitle": "Песенка для малышей",
    "bye": "Спокойной ночи!",
    "bpm": 104,
    "lines": (
        verse(V1, 0.05, ["chicken"]) + chorus(0.2, FRIENDS)
        + verse(V2, 0.3, ["cow", "sheep"]) + chorus(0.35, FRIENDS)
        + verse(V3, 0.5, [], field=1.0) + chorus(0.55, FRIENDS)
        + verse(V4, 0.85, ["duck"]) + chorus(0.97, FRIENDS)
        + verse(OUTRO, 1.0, ["duck"])
    ),
}

COUNT = [
    ("cow", ["Вот одна корова, раз!", "Му-у! Сказала нам сейчас."], "Один! Ура!"),
    ("sheep", ["Две овечки, вот и два,", "Кучерявая голова!"], "Два! Ура-ура!"),
    ("duck", ["Три утёнка, это три,", "Кря-кря-кря, смотри, смотри!"], "Три! Вот это да!"),
    ("chicken", ["Четыре курочки пришли,", "Ко-ко-ко, зерно нашли!"], "Четыре! Вперёд!"),
    ("pig", ["Пять поросят бегут гурьбой,", "Хрю-хрю-хрю, пойдём со мной!"], "Пять! Отлично!"),
    ("bunny", ["Шесть зайчат, прыг-скок, прыг-скок,", "Через луг и через мосток!"], "Шесть! Весело!"),
    ("apple", ["Семь румяных яблок в ряд,", "Всех на свете угостят!"], "Семь! Как вкусно!"),
    ("sunflower", ["Восемь солнышек-цветов,", "Нет красивее садов!"], "Восемь! Красота!"),
    ("balloon", ["Девять шариков летят,", "В небо синее глядят!"], "Девять! Полетели!"),
    ("star", ["Десять звёздочек блестят,", "Пересчитать их всех хотят!"], "Десять! Мы молодцы!"),
]

count_lines = [
    L("Привет, малыши! Мы едем считать,", sky=0.25),
    L("Синий трактор будет всем помогать!", sky=0.25),
] + chorus(0.25)
for i, (kind, pair, reply) in enumerate(COUNT, 1):
    sky = 0.25 + 0.04 * i
    g = "n%d" % i
    cnt = dict(kind=kind, n=i)
    count_lines += [
        L(pair[0], sky=sky, count=cnt, group=g),
        L(pair[1], sky=sky, count=cnt, group=g),
        L(reply, speaker="aidar", bars=1, sky=sky, count=cnt, group=g, mouth=True),
    ]
count_lines += chorus(0.7)
count_lines += [L("Мы считали до десяти,", sky=0.75), L("Ну а теперь пора идти!", sky=0.8)]

count = {
    "title": "Считаем с синим трактором",
    "subtitle": "Учим цифры от 1 до 10",
    "bye": "Пока, малыши!",
    "bpm": 108,
    "lines": count_lines,
}

VIDEOS = {"song": song, "count": count}
