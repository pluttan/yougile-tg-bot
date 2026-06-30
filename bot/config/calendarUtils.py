import calendar
from datetime import date, timedelta


class CalendarKeyboard:
    WEEKDAYS = ['пн', 'вт', 'ср', 'чт', 'пт', 'сб', 'вс']
    MONTHS = ['', 'янв', 'фев', 'мар', 'апр', 'май', 'июн', 
              'июл', 'авг', 'сен', 'окт', 'ноя', 'дек']
    
    @staticmethod
    def get_month_calendar(year, month):
        cal = calendar.Calendar(firstweekday=0)
        weeks = cal.monthdayscalendar(year, month)
        return weeks
    
    @staticmethod
    def get_keyboard(year=None, month=None):
        today = date.today()
        if year is None:
            year = today.year
        if month is None:
            month = today.month
        
        weeks = CalendarKeyboard.get_month_calendar(year, month)
        
        keys = []
        
        month_name = CalendarKeyboard.MONTHS[month]
        keys.append(['◂', f'{month_name} {year}', '▸'])
        
        keys.append(CalendarKeyboard.WEEKDAYS)
        
        for week in weeks:
            row = []
            for day in week:
                if day == 0:
                    row.append(' ')
                else:
                    d = date(year, month, day)
                    if d == today:
                        row.append(f'•{day}')
                    elif d < today:
                        row.append(f' {day}' if day < 10 else str(day))
                    else:
                        row.append(str(day))
            keys.append(row)
        
        keys.append(['✗'])
        
        return keys, year, month
    
    @staticmethod
    def get_months_keyboard(year):
        keys = []
        keys.append([f'◂ {year} ▸'])
        keys.append([CalendarKeyboard.MONTHS[1], CalendarKeyboard.MONTHS[2], CalendarKeyboard.MONTHS[3], CalendarKeyboard.MONTHS[4]])
        keys.append([CalendarKeyboard.MONTHS[5], CalendarKeyboard.MONTHS[6], CalendarKeyboard.MONTHS[7], CalendarKeyboard.MONTHS[8]])
        keys.append([CalendarKeyboard.MONTHS[9], CalendarKeyboard.MONTHS[10], CalendarKeyboard.MONTHS[11], CalendarKeyboard.MONTHS[12]])
        keys.append(['✗'])
        return keys
    
    @staticmethod
    def parse_nav(text, current_year, current_month):
        if text == '◂':
            month = current_month - 1
            year = current_year
            if month < 1:
                month = 12
                year -= 1
            return year, month, False
        elif text == '▸':
            month = current_month + 1
            year = current_year
            if month > 12:
                month = 1
                year += 1
            return year, month, False
        
        for i, m in enumerate(CalendarKeyboard.MONTHS):
            if i > 0 and m in text and str(current_year) in text:
                return current_year, current_month, True
        
        return None, None, False
    
    @staticmethod
    def parse_year_nav(text, current_year):
        if text.startswith('◂'):
            return current_year - 1
        elif text.endswith('▸'):
            return current_year + 1
        return None
    
    @staticmethod
    def parse_month_select(text):
        for i, m in enumerate(CalendarKeyboard.MONTHS):
            if i > 0 and text == m:
                return i
        return None
    
    @staticmethod
    def parse_date(text, current_year, current_month):
        clean = text.replace('•', '').strip()
        if clean.isdigit():
            day = int(clean)
            if 1 <= day <= 31:
                try:
                    d = date(current_year, current_month, day)
                    return d.strftime('%d.%m.%Y')
                except ValueError:
                    pass
        return None
    
    @staticmethod
    def get_header(year, month):
        month_name = CalendarKeyboard.MONTHS[month]
        return f'{month_name} {year}'
    
    @staticmethod
    def get_time_keyboard():
        keys = []
        keys.append(['06:00', '07:00', '08:00', '09:00'])
        keys.append(['10:00', '11:00', '12:00', '13:00'])
        keys.append(['14:00', '15:00', '16:00', '17:00'])
        keys.append(['18:00', '19:00', '20:00', '21:00'])
        keys.append(['22:00', '23:00', '00:00', 'без'])
        return keys
    
    @staticmethod
    def parse_time(text):
        if text == 'без':
            return ''
        if ':' in text and len(text) == 5:
            parts = text.split(':')
            if len(parts) == 2 and parts[0].isdigit() and parts[1].isdigit():
                h, m = int(parts[0]), int(parts[1])
                if 0 <= h <= 23 and 0 <= m <= 59:
                    return text
        return None
