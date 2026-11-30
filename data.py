# -*- coding: utf-8 -*-
"""Каталоги, цены и тексты игры. Валюта — доллары ($)."""

START_MONEY = 1000
TRANSFER_LIMIT_DAY = 50_000
DEPOSIT_RATE_DAY = 0.03
DAILY_BASE = 1500
DAILY_STREAK_STEP = 250
DAILY_MAX = 10_000
TAX_INCOME = 0.02
TAX_BET = 0.05
NICK_COST = 5_000
CLAN_CREATE_COST = 50_000
LEVEL_STEP = 1_000

RULES = (
    "📜 <b>ПРАВИЛА ИГРЫ</b>\n\n"
    "1. Всё имущество и деньги — виртуальные, реальной ценности не имеют.\n"
    "2. Оскорбления, спам и попытки обмануть бота — бан.\n"
    "3. Ограбления, войны кланов и казино — часть ролевой игры, не переходите "
    "на личности.\n"
    "4. Промокоды нельзя передавать без разрешения админа.\n"
    "5. Админ вправе изъять имущество, полученное через баги.\n"
    "6. Ставки только на игровую валюту. Реальных денег в боте нет."
)

# type: car / house / yacht / plane / phone / heli
ITEMS = {
    # машины — реальные модели
    "car_1": {"name": "Lada Vesta", "price": 12_000, "type": "car"},
    "car_2": {"name": "Toyota Camry", "price": 35_000, "type": "car"},
    "car_3": {"name": "BMW 5 Series", "price": 120_000, "type": "car"},
    "car_4": {"name": "Mercedes-Benz E-Class", "price": 180_000, "type": "car"},
    "car_5": {"name": "Audi Q7", "price": 260_000, "type": "car"},
    "car_6": {"name": "Porsche 911 Turbo S", "price": 900_000, "type": "car"},
    "car_7": {"name": "Lamborghini Huracán", "price": 2_400_000, "type": "car"},
    "car_8": {"name": "Rolls-Royce Ghost", "price": 4_500_000, "type": "car"},
    # дома и квартиры
    "house_1": {"name": "Квартира-студия", "price": 40_000, "type": "house"},
    "house_2": {"name": "Дом в пригороде", "price": 150_000, "type": "house"},
    "house_3": {"name": "Пентхаус в центре", "price": 800_000, "type": "house"},
    "house_4": {"name": "Особняк с бассейном", "price": 3_000_000, "type": "house"},
    "house_5": {"name": "Резиденция на Рублёвке", "price": 10_000_000, "type": "house"},
    # яхты — реальные бренды
    "yacht_1": {"name": "Bayliner VR5", "price": 300_000, "type": "yacht"},
    "yacht_2": {"name": "Princess F45", "price": 1_500_000, "type": "yacht"},
    "yacht_3": {"name": "Sunseeker Predator 75", "price": 6_000_000, "type": "yacht"},
    "yacht_4": {"name": "Azimut Grande 32M", "price": 25_000_000, "type": "yacht"},
    "yacht_5": {"name": "Benetti 108 Tradition", "price": 60_000_000, "type": "yacht"},
    # самолёты
    "plane_1": {"name": "Cessna 172 Skyhawk", "price": 900_000, "type": "plane"},
    "plane_2": {"name": "Cirrus SR22", "price": 2_200_000, "type": "plane"},
    "plane_3": {"name": "Embraer Phenom 300", "price": 25_000_000, "type": "plane"},
    "plane_4": {"name": "Gulfstream G650", "price": 80_000_000, "type": "plane"},
    "plane_5": {"name": "Boeing BBJ 737", "price": 150_000_000, "type": "plane"},
    # телефоны
    "phone_1": {"name": "Nokia 3310", "price": 1_500, "type": "phone"},
    "phone_2": {"name": "Xiaomi Redmi Note", "price": 18_000, "type": "phone"},
    "phone_3": {"name": "iPhone 16", "price": 120_000, "type": "phone"},
    "phone_4": {"name": "Samsung Galaxy S25 Ultra", "price": 160_000, "type": "phone"},
    # вертолёты
    "heli_1": {"name": "Robinson R44", "price": 700_000, "type": "heli"},
    "heli_2": {"name": "Bell 407", "price": 2_500_000, "type": "heli"},
    "heli_3": {"name": "Airbus H125", "price": 5_000_000, "type": "heli"},
    "heli_4": {"name": "Ми-8 VIP", "price": 9_000_000, "type": "heli"},
}

BIZ = {
    "coffee": {"name": "Кофейня", "price": 25_000, "income": 1_500},
    "shop": {"name": "Магазин", "price": 100_000, "income": 6_000},
    "factory": {"name": "Завод", "price": 500_000, "income": 35_000},
    "bank": {"name": "Банк", "price": 2_000_000, "income": 160_000},
    "oil": {"name": "Нефтевышка", "price": 10_000_000, "income": 900_000},
}

CASES = {
    "common": {"name": "Обычный кейс", "price": 5_000,
               "rewards": [("money", 0, 2000, "broke"), ("money", 2000, 7000, "ok"),
                           ("money", 7000, 15000, "rich")]},
    "rare": {"name": "Редкий кейс", "price": 25_000,
             "rewards": [("money", 0, 5000, "broke"), ("money", 5000, 40000, "ok"),
                         ("btc", 0.0005, 0.004, "btc"), ("item", "car_2", 1, "car")]},
    "legend": {"name": "Легендарный кейс", "price": 150_000,
               "rewards": [("money", 0, 30000, "broke"), ("money", 30000, 250000, "ok"),
                           ("btc", 0.002, 0.02, "btc"), ("item", "car_6", 1, "car"),
                           ("item", "yacht_2", 1, "yacht")]},
}

BUSINESSES = BIZ
CASES_LIST = CASES

UPGRADES = {
    "mine": {"name": "Шахта", "price": 15_000, "hint": "больше руды за копку"},
    "quarry": {"name": "Карьер", "price": 30_000, "hint": "руда каждые 30 минут"},
    "farm": {"name": "Майнинг-ферма", "price": 120_000, "hint": "место под оборудование"},
    "generator": {"name": "Генератор", "price": 40_000, "hint": "доход каждые 60 минут"},
    "tree": {"name": "Денежное дерево", "price": 10_000, "hint": "урожай раз в сутки"},
    "garden": {"name": "Сад", "price": 20_000, "hint": "зелья и урожай"},
}

POTIONS = {
    1: {"name": "Зелье удачи", "price": 12_000, "effect": "следующая игра +25% шанс"},
    2: {"name": "Зелье богатства", "price": 30_000, "effect": "+10% к доходу на час"},
    3: {"name": "Зелье силы", "price": 50_000, "effect": "защита от ограбления 2 часа"},
}

MAGIC = [
    "Да.", "Нет.", "Возможно.", "Спроси позже.", "Определённо да.",
    "Даже не думай.", "Звёзды против.", "Всё получится.", "Рискни.", "Не сейчас.",
]
PHRASES = [
    "Сегодня твой день — деньги любят смелых.",
    "Не все потеряно, пока есть кейсы.",
    "Тот, кто копает, всегда найдёт руду.",
    "Казна штата помнит всех.",
    "Богатство — это не про деньги, а про количество кейсов.",
    "Удача приходит к тем, кто жмёт бонус.",
]
LUCK_REWARDS = [(50, 400), (100, 900), (300, 1500), (1000, 3000)]

WORDS_TOP_LIMIT = 10
