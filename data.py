# -*- coding: utf-8 -*-
"""Каталоги, цены и тексты игры."""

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
    # машины
    "car_1": {"name": "Лада Калина", "price": 5_000, "type": "car"},
    "car_2": {"name": "Ford Focus", "price": 25_000, "type": "car"},
    "car_3": {"name": "BMW M5", "price": 180_000, "type": "car"},
    "car_4": {"name": "Mercedes AMG GT", "price": 600_000, "type": "car"},
    "car_5": {"name": "Porsche 911 Turbo", "price": 1_200_000, "type": "car"},
    "car_6": {"name": "Lamborghini Aventador", "price": 2_400_000, "type": "car"},
    # дома
    "house_1": {"name": "Квартира-студия", "price": 40_000, "type": "house"},
    "house_2": {"name": "Дом в пригороде", "price": 150_000, "type": "house"},
    "house_3": {"name": "Пентхаус", "price": 800_000, "type": "house"},
    "house_4": {"name": "Особняк в центре", "price": 3_000_000, "type": "house"},
    "house_5": {"name": "Загородная резиденция", "price": 10_000_000, "type": "house"},
    # яхты
    "yacht_1": {"name": "Катамаран", "price": 300_000, "type": "yacht"},
    "yacht_2": {"name": "Яхта Princess", "price": 1_500_000, "type": "yacht"},
    "yacht_3": {"name": "Мегаяхта 60м", "price": 6_000_000, "type": "yacht"},
    "yacht_4": {"name": "Круизный лайнер", "price": 25_000_000, "type": "yacht"},
    # самолёты
    "plane_1": {"name": "Цесна 172", "price": 900_000, "type": "plane"},
    "plane_2": {"name": "Бизнес-джет Embraer", "price": 5_000_000, "type": "plane"},
    "plane_3": {"name": "Гольфстрим G650", "price": 25_000_000, "type": "plane"},
    "plane_4": {"name": "Boeing 737 частный", "price": 80_000_000, "type": "plane"},
    # телефоны
    "phone_1": {"name": "Кнопочный Nokia", "price": 1_500, "type": "phone"},
    "phone_2": {"name": "Xiaomi Redmi", "price": 18_000, "type": "phone"},
    "phone_3": {"name": "iPhone 16", "price": 120_000, "type": "phone"},
    "phone_4": {"name": "iPhone Pro Max 1ТБ", "price": 300_000, "type": "phone"},
    # вертолёты
    "heli_1": {"name": "Robinson R44", "price": 700_000, "type": "heli"},
    "heli_2": {"name": "Airbus H125", "price": 2_500_000, "type": "heli"},
    "heli_3": {"name": "Ми-8 VIP", "price": 9_000_000, "type": "heli"},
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
                           ("btc", 0.002, 0.02, "btc"), ("item", "car_5", 1, "car"),
                           ("item", "yacht_1", 1, "yacht")]},
}

BUSINESSES = BIZ
CASES_LIST = CASES

# улучшения: ключ -> (название, цена базы, что даёт)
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
    "Удача приходит к тем, кто жмёт /бонус.",
]
LUCK_REWARDS = [(50, 400), (100, 900), (300, 1500), (1000, 3000)]

WORDS_TOP_LIMIT = 10
