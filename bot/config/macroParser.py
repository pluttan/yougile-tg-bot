import re
from datetime import datetime, date


class MacroParser:
    
    PRIORITY_MAP = {
        'A': 'A', 'B': 'B', 'C': 'C', 'D': 'D',
        'А': 'A', 'Б': 'B', 'В': 'C', 'Г': 'D',
        'а': 'A', 'б': 'B', 'в': 'C', 'г': 'D',
        'a': 'A', 'b': 'B', 'c': 'C', 'd': 'D',
    }
    
    @staticmethod
    def parse(text):
        result = {
            'title': '',
            'priority': None,
            'completed': None,
            'labels': [],
            'deadline': None,
            'path': None,
            'description': None
        }
        
        if not text:
            return result
        
        remaining = text
        
        priority_match = re.search(r'\+([ABCDabcdАБВГабвг])\b', remaining)
        if priority_match:
            char = priority_match.group(1)
            result['priority'] = MacroParser.PRIORITY_MAP.get(char, 'D')
            remaining = remaining[:priority_match.start()] + remaining[priority_match.end():]
        
        if '+o' in remaining or '+O' in remaining:
            result['completed'] = True
            remaining = re.sub(r'\+[oO]\b', '', remaining)
        
        label_matches = re.findall(r'\+x(\S+)', remaining)
        for label in label_matches:
            result['labels'].append(label)
        remaining = re.sub(r'\+x\S+', '', remaining)
        
        deadline = MacroParser._parse_deadline(remaining)
        if deadline:
            result['deadline'] = deadline['value']
            remaining = remaining[:deadline['start']] + remaining[deadline['end']:]
        
        path_match = re.search(r'\+p(\S+)', remaining)
        if path_match:
            result['path'] = path_match.group(1)
            remaining = remaining[:path_match.start()] + remaining[path_match.end():]
        
        desc_match = re.search(r'\+d\s+(.+?)(?=\+[a-zA-Z]|$)', remaining)
        if desc_match:
            result['description'] = desc_match.group(1).strip()
            remaining = remaining[:desc_match.start()] + remaining[desc_match.end():]
        
        result['title'] = ' '.join(remaining.split()).strip()
        
        return result
    
    @staticmethod
    def _parse_deadline(text):
        from datetime import timedelta
        today = date.today()
        
        # Текстовые дедлайны
        text_deadlines = {
            r'\+t[Сс]егодня': today,
            r'\+t[Зз]автра': today + timedelta(days=1),
            r'\+t[Нн]еделя': today + timedelta(days=7),
            r'\+t[Нн]еделю': today + timedelta(days=7),
        }
        
        for pattern, target_date in text_deadlines.items():
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                value = target_date.strftime('%d.%m.%Y')
                return {'value': value, 'start': match.start(), 'end': match.end()}
        
        patterns = [
            (r'\+t(\d{1,2})\.(\d{1,2})\.(\d{2,4}),(\d{1,2}):(\d{2})', 'full_datetime'),
            (r'\+t(\d{1,2})\.(\d{1,2})\.(\d{2,4})', 'date_with_year'),
            (r'\+t(\d{1,2})\.(\d{1,2}),(\d{1,2}):(\d{2})', 'date_time'),
            (r'\+t(\d{1,2})\.(\d{1,2})', 'date_only'),
        ]
        
        for pattern, ptype in patterns:
            match = re.search(pattern, text)
            if match:
                try:
                    value = MacroParser._build_deadline(match, ptype)
                    if value:
                        return {'value': value, 'start': match.start(), 'end': match.end()}
                except:
                    continue
        return None
    
    @staticmethod
    def _build_deadline(match, ptype):
        today = date.today()
        
        if ptype == 'full_datetime':
            day, month, year, hour, minute = match.groups()
            year = int(year)
            if year < 100:
                year += 2000
            return f"{int(day):02d}.{int(month):02d}.{year} {int(hour):02d}:{minute}"
        
        elif ptype == 'date_with_year':
            day, month, year = match.groups()
            year = int(year)
            if year < 100:
                year += 2000
            return f"{int(day):02d}.{int(month):02d}.{year}"
        
        elif ptype == 'date_time':
            day, month, hour, minute = match.groups()
            year = today.year
            target = date(year, int(month), int(day))
            if target < today:
                year += 1
            return f"{int(day):02d}.{int(month):02d}.{year} {int(hour):02d}:{minute}"
        
        elif ptype == 'date_only':
            day, month = match.groups()
            year = today.year
            target = date(year, int(month), int(day))
            if target < today:
                year += 1
            return f"{int(day):02d}.{int(month):02d}.{year}"
        
        return None
    
    @staticmethod
    def format_priority(title, priority):
        if priority == 'A':
            return title.upper()
        return title
    
    @staticmethod
    def priority_sort_key(priority):
        order = {'A': 0, 'B': 1, 'C': 2, 'D': 3, None: 3}
        return order.get(priority, 3)
