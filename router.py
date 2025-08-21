import logging
from datetime import datetime, timedelta
from aiogram import Bot, Router, F, html
from aiogram.filters import CommandStart
from aiogram.types import Message, LabeledPrice, PreCheckoutQuery, ContentType, InlineKeyboardButton, InlineKeyboardMarkup
from aiogram.exceptions import TelegramBadRequest
import config
from app.database import Database
from app import keyboards as kb
from app.validators import DataValidator

router = Router()
#db = Database()

# Цены для разных периодов подписки
PRICES = {
    1: LabeledPrice(label="1 месяц", amount=30 * 100),  # 30 BYN
    3: LabeledPrice(label="3 месяца", amount=80 * 100),  # 80 BYN (скидка ~11%)
    6: LabeledPrice(label="6 месяцев", amount=150 * 100),  # 150 BYN (скидка ~17%)
}


@router.message(CommandStart())
async def command_start_handler(message: Message, db: Database) -> None:
    """Обработчик команды /start"""
    user = await db.get_user(message.from_user.id)

    if user and datetime.fromisoformat(user['sub_end']) > datetime.now():
        # Пользователь уже подписан
        end_date = datetime.fromisoformat(user['sub_end'])
        await message.answer(
            f"Привет, {html.bold(message.from_user.full_name)}!\n\n"
            f"У вас уже есть активная подписка до {end_date.strftime('%d.%m.%Y')}.\n"
            f"Вы можете продлить подписку или получить статистику.",
            reply_markup=kb.main_menu()
        )
    else:
        await message.answer(
            f"Добро пожаловать, {html.bold(message.from_user.full_name)}!\n\n"
            f"🔐 Приглашаю присоединиться к приватному каналу 'Пространство вариантов'\n\n"
            f"💰 Тарифы:\n"
            f"• 1 месяц - 30 BYN\n"
            f"• 3 месяца - 80 BYN (скидка 11%)\n"
            f"• 6 месяцев - 150 BYN (скидка 17%)\n\n"
            f"Выберите подходящий тариф:",
            reply_markup=kb.subscription_plans()
        )


@router.callback_query(F.data.startswith("subscribe_"))
async def handle_subscription(callback_query, bot: Bot) -> None:
    """Обработка выбора тарифа"""
    # Получаем '1', '3' или '6' из 'subscribe_1'
    months = int(callback_query.data.split("_")[1])
    # Валидируем полученное значение
    months = DataValidator.validate_subscription_months(months)
    if months is None:
            logging.warning(f"Получен некорректный callback_data: {callback_query.data}")
            await callback_query.message.answer("Произошла ошибка. Пожалуйста, попробуйте еще раз.")
            await callback_query.answer()
            return

    if config.PAYMENTS_TOKEN.split(":")[1] == "TEST":
        await callback_query.message.answer("⚠️ Тестовый режим оплаты!")

    title_map = {1: "1 месяц", 3: "3 месяца", 6: "6 месяцев"}

    try:
        await bot.send_invoice(
            chat_id=callback_query.message.chat.id,
            title=f"Подписка на {title_map[months]}",
            description=f"Активация подписки на канал на {title_map[months]}",
            payload=f"subscription_{months}",
            currency="byn",
            prices=[PRICES[months]],
            provider_token=config.PAYMENTS_TOKEN,
            start_parameter=f"{months}-month-subscription",
        )
        await callback_query.answer()
    except Exception as e:
        logging.error(f"Ошибка при отправке инвойса: {e}")
        await callback_query.message.answer("Произошла ошибка. Попробуйте позже.")


@router.pre_checkout_query()
async def process_pre_checkout_query(pre_checkout_query: PreCheckoutQuery, bot: Bot) -> None:
    """Обработка предварительной проверки оплаты"""
    await bot.answer_pre_checkout_query(pre_checkout_query.id, ok=True)


@router.message(F.content_type == ContentType.SUCCESSFUL_PAYMENT)
async def successful_payment(message: Message, bot: Bot, db: Database) -> None:
    """Обработка успешной оплаты"""
    user = message.from_user
    payment = message.successful_payment

    # Извлекаем количество месяцев из payload
    months = int(payment.invoice_payload.split("_")[1]) if "_" in payment.invoice_payload else 1

    logging.info(f"Успешная оплата от пользователя {user.id} на {months} месяц(ев)")

    # Добавляем/продлеваем подписку
    success = await db.add_or_extend_subscription(user, months)

    if not success:
        await message.answer("Произошла ошибка при обработке платежа. Обратитесь к администратору.")
        return

    # Создаем пригласительную ссылку
    try:
        expiration_date = datetime.now() + timedelta(hours=24)  # 24 часа вместо 5 минут
        link = await bot.create_chat_invite_link(
            chat_id=config.CHANNEL_ID,
            name=f"Подписка {user.full_name}",
            expire_date=expiration_date,
            member_limit=1,
            creates_join_request=False
        )

        await message.answer(
            f"✅ Платеж {payment.total_amount // 100} {payment.currency} прошел успешно!\n\n"
            f"🎉 Ваша подписка активирована на {months} месяц(ев)\n\n"
            f"🔗 Ссылка на приватный канал (действует 24 часа):\n{link.invite_link}\n\n"
            f"💡 Сохраните эту ссылку!",
            reply_markup=kb.main_menu()
        )

        # Уведомляем администраторов
        await notify_admins(bot, user, months, payment.total_amount // 100)

    except TelegramBadRequest as e:
        logging.error(f"Ошибка при создании пригласительной ссылки: {e}")
        await message.answer(
            f"✅ Платеж прошел успешно, но возникла проблема с созданием ссылки.\n"
            f"Обратитесь к администратору для получения доступа."
        )


async def notify_admins(bot: Bot, user, months: int, amount: int) -> None:
    """Уведомление администраторов о новой оплате"""
    try:
        admins = await bot.get_chat_administrators(chat_id=config.CHANNEL_ID)
        message_text = (
            f"💰 Новая оплата!\n\n"
            f"👤 Пользователь: {html.bold(user.full_name)}\n"
            f"🆔 Username: @{user.username or 'не указан'}\n"
            f"🔢 ID: {user.id}\n"
            f"📅 Период: {months} месяц(ев)\n"
            f"💵 Сумма: {amount} BYN"
        )

        for admin in admins:
            if not admin.user.is_bot:
                try:
                    await bot.send_message(admin.user.id, message_text)
                except Exception as e:
                    logging.warning(f"Не удалось отправить уведомление админу {admin.user.id}: {e}")
    except Exception as e:
        logging.error(f"Ошибка при уведомлении администраторов: {e}")

@router.message(F.text == "💳 Подписаться")
async def subscribe_button_handler(message: Message, db: Database) -> None:
    """Обработчик кнопки 'Подписаться' из главного меню"""
    user = await db.get_user(message.from_user.id)

    if user and datetime.fromisoformat(user['sub_end']) > datetime.now():
        # У пользователя уже есть активная подписка
        end_date = datetime.fromisoformat(user['sub_end'])
        days_left = (end_date - datetime.now()).days

        await message.answer(
            f"У вас уже есть активная подписка!\n\n"
            f"📅 Действует до: {end_date.strftime('%d.%m.%Y')}\n"
            f"⏰ Осталось дней: {days_left}\n\n"
            f"💡 Вы можете продлить подписку заранее:",
            reply_markup=kb.subscription_plans()
        )
    else:
        # Показываем тарифы для нового пользователя или с истекшей подпиской
        await message.answer(
            f"🔐 Выберите тариф для доступа к приватному каналу 'Пространство вариантов':\n\n"
            f"💰 Доступные тарифы:\n"
            f"• 1 месяц - 30 BYN\n"
            f"• 3 месяца - 80 BYN (скидка 11%) 🔥\n"
            f"• 6 месяцев - 150 BYN (скидка 17%) ⭐\n\n"
            f"💎 Чем больше период - тем выгоднее цена!",
            reply_markup=kb.subscription_plans()
        )

@router.message(F.text == "📊 Моя подписка")
async def my_subscription(message: Message, db: Database) -> None:
    """Информация о подписке пользователя"""
    user_data = await db.get_user(message.from_user.id)

    if not user_data:
        await message.answer(
            "У вас пока нет подписки. Оформите её прямо сейчас!",
            reply_markup=kb.subscription_plans()
        )
        return

    sub_end = datetime.fromisoformat(user_data['sub_end'])
    days_left = (sub_end - datetime.now()).days

    if days_left > 0:
        status = f"✅ Активна (осталось {days_left} дн.)"
    else:
        status = "❌ Истекла"

    await message.answer(
        f"📊 Информация о вашей подписке:\n\n"
        f"Статус: {status}\n"
        f"Дата окончания: {sub_end.strftime('%d.%m.%Y')}\n"
        f"Количество оплат: {user_data.get('payment_count', 1)}\n\n"
        f"💡 Можете продлить подписку заранее!",
        reply_markup=kb.main_menu()
    )

@router.message(F.text == "❓ Помощь")
async def help_button_handler(message: Message, db: Database) -> None:
    """Обработчик кнопки 'Помощь' из главного меню"""
    help_text = f"""
🤖 <b>Помощь по боту</b>

<b>📋 Основные команды:</b>
• 💳 Подписаться - выбрать и оплатить тариф
• 📊 Моя подписка - информация о вашей подписке
• ❓ Помощь - это сообщение

<b>💰 Тарифы:</b>
• 1 месяц - 30 BYN
• 3 месяца - 80 BYN (экономия ~11%)
• 6 месяцев - 150 BYN (экономия ~17%)

<b>💳 Способы оплаты:</b>
• Банковские карты Visa/MasterCard
• Белорусские банковские карты

<b>🔔 Напоминания:</b>
• За 3 дня до окончания подписки
• За 1 день до окончания подписки

<b>⚠️ Важно знать:</b>
• После оплаты вы получите ссылку на канал (действует 24 часа)
• При истечении подписки доступ к каналу автоматически закрывается
• Можно продлить подписку заранее - дни суммируются

<b>❓ Возникли вопросы?</b>
Обратитесь к администратору: @admin_username
    """

    # Добавляем информацию о текущей подписке, если она есть
    user = await db.get_user(message.from_user.id)
    if user:
        sub_end = datetime.fromisoformat(user['sub_end'])
        days_left = (sub_end - datetime.now()).days

        if days_left > 0:
            help_text += f"\n<b>📊 Ваша текущая подписка:</b>\n"
            help_text += f"• Активна до: {sub_end.strftime('%d.%m.%Y')}\n"
            help_text += f"• Осталось дней: {days_left}"

    await message.answer(help_text, reply_markup=kb.main_menu())

# Дополнительно: обработчик неизвестных команд/сообщений
@router.message()
async def unknown_message_handler(message: Message) -> None:
    """Обработчик неизвестных сообщений"""
    # Игнорируем системные сообщения
    if message.content_type != ContentType.TEXT:
        return

    await message.answer(
        "🤔 Не понимаю эту команду.\n\n"
        "Используйте кнопки меню или команду /help для получения справки.",
        reply_markup=kb.main_menu()
    )