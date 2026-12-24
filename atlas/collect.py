"""Лабораторная по открытому каталогу преподавателей РГПУ."""
from __future__ import annotations

import argparse
import csv
import gzip
import json
import re
import time
from itertools import islice
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import urljoin, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener
from urllib.robotparser import RobotFileParser

from bs4 import BeautifulSoup
from lxml import html as lx

BASE = 'https://atlas.herzen.spb.ru'
AGENT = 'HerzenCoursework/1.0'
PROFILE_PATH = re.compile(r'/teachers/[0-9]+')
EMAIL = re.compile(r'[\w.+-]+@(?:[\w-]+\.)*herzen\.spb\.ru', re.I)
PHONE = re.compile(r'(?<!\d)(?:(?:\+7|8)[\s.-]*)?(?:\(\d{3}\)|\d{3})[\s.-]*\d{3}[\s.-]*\d{2}[\s.-]*\d{2}(?!\d)')
MAX_DOCUMENT_BYTES = 24_000_000


def clean(value: str) -> str:
    return ' '.join(value.split())


def profile_links(anchors):
    result = {}
    for href, text in anchors:
        url = urlsplit(urljoin(BASE, href))
        name = clean(text)
        if url.scheme == 'https' and url.netloc == urlsplit(BASE).netloc and PROFILE_PATH.fullmatch(url.path) and name:
            result[BASE + url.path] = name
    return result


def contacts(elements):
    emails, phones = set(), set()
    for value in elements:
        emails.update(EMAIL.findall(value))
        if EMAIL.search(value):
            continue
        phones.update(clean(phone) for phone in PHONE.findall(value))
    return '; '.join(sorted(emails)), '; '.join(sorted(phones))


class BeautifulSoupParser:
    @staticmethod
    def listing(document):
        soup = BeautifulSoup(document, 'html.parser')
        return profile_links((a['href'], a.get_text(' ', strip=True)) for a in soup.select('a[href]'))

    @staticmethod
    def profile(document):
        soup = BeautifulSoup(document, 'html.parser')
        home = soup.select_one('#home')
        if home is None:
            raise ValueError('В профиле отсутствует раздел #home')
        return contacts(
            clean(node.get_text(' ', strip=True)) + ' ' + node.get('href', '').removeprefix('tel:')
            for node in home.select('h1.text-m, a[href^="mailto:"], a[href^="tel:"]')
        )


class LxmlParser:
    @staticmethod
    def listing(document):
        tree = lx.fromstring(document)
        return profile_links((a.get('href'), ' '.join(a.itertext())) for a in tree.xpath('//a[@href]'))

    @staticmethod
    def profile(document):
        tree = lx.fromstring(document)
        homes = tree.xpath('//*[@id="home"]')
        if not homes:
            raise ValueError('В профиле отсутствует раздел #home')
        elements = homes[0].xpath(
            './/h1[contains(concat(" ", normalize-space(@class), " "), " text-m ")]'
            ' | .//a[starts-with(@href, "mailto:") or starts-with(@href, "tel:")]'
        )
        return contacts(' '.join(node.itertext()) + ' ' + node.get('href', '').removeprefix('tel:') for node in elements)


class SameOriginRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        url = urlsplit(newurl)
        if url.scheme != 'https' or url.netloc != urlsplit(BASE).netloc:
            raise ValueError(f'Перенаправление за пределы каталога: {url.netloc}')
        return super().redirect_request(req, fp, code, msg, headers, newurl)


class Atlas:
    def __init__(self, delay):
        self.delay = delay
        self.last_request = 0.0
        self.opener = build_opener(SameOriginRedirect())
        robots_url = BASE + '/robots.txt'
        self.robots = RobotFileParser(robots_url)
        try:
            self.robots.parse(self.fetch(robots_url).splitlines())
        except HTTPError as error:
            if error.code != 404:
                raise
            self.robots.allow_all = True
        self.delay = max(self.delay, self.robots.crawl_delay(AGENT) or 0)

    def fetch(self, url):
        if url != BASE + '/robots.txt' and not self.robots.can_fetch(AGENT, url):
            raise ValueError(f'robots.txt запрещает запрос {urlsplit(url).path}')
        time.sleep(max(0, self.delay - (time.monotonic() - self.last_request)))
        self.last_request = time.monotonic()
        request = Request(url, headers={'User-Agent': AGENT, 'Accept-Encoding': 'gzip'})
        with self.opener.open(request, timeout=15) as response:
            if response.headers.get('Content-Encoding') == 'gzip':
                with gzip.GzipFile(fileobj=response) as decoded:
                    raw = decoded.read(MAX_DOCUMENT_BYTES + 1)
            else:
                raw = response.read(MAX_DOCUMENT_BYTES + 1)
            if len(raw) > MAX_DOCUMENT_BYTES:
                raise ValueError(f'Слишком большой HTTP-ответ для {urlsplit(url).path}')
            return raw.decode(response.headers.get_content_charset('utf-8'))


def write_csv(path, people, inspected):
    with path.open('w', encoding='utf-8-sig', newline='') as target:
        writer = csv.writer(target)
        writer.writerow(['ФИО', 'Профиль', 'Рабочая почта', 'Телефон', 'Профиль проверен'])
        for url, name in people.items():
            email, phone = inspected.get(url, ('', ''))
            writer.writerow([name, url, email, phone, 'да' if url in inspected else 'нет'])


def resume_from(path, parser, last_page):
    state = json.loads(path.with_suffix('.json').read_text(encoding='utf-8'))
    if state['parser'] != parser:
        raise ValueError('Для продолжения укажите тот же режим парсера.')
    last_saved_page = max((int(page) for page in state['pages']), default=0)
    if last_saved_page > last_page:
        raise ValueError('Последняя страница меньше уже обработанного диапазона.')
    people, inspected = {}, {}
    with path.open(encoding='utf-8-sig', newline='') as source:
        for row in csv.DictReader(source):
            url = row['Профиль']
            if url not in profile_links([(url, row['ФИО'])]):
                raise ValueError('В сохранённом CSV есть ссылка за пределами каталога.')
            people[url] = row['ФИО']
            if row['Профиль проверен'] == 'да':
                inspected[url] = row['Рабочая почта'], row['Телефон']
    if len(people) != state['profiles_total'] or len(inspected) != state['profiles_checked']:
        raise ValueError('Сохранённые CSV и JSON не соответствуют друг другу.')
    return people, inspected, state, last_saved_page + 1


def main():
    command = argparse.ArgumentParser(description=__doc__)
    command.add_argument('--last-page', type=int, choices=range(1, 55), default=1, metavar='1..54')
    command.add_argument('--profiles', type=int, default=5, help='Число профилей; -1 означает все')
    command.add_argument('--delay', type=float, default=1.25, help='Секунд между началами запросов')
    command.add_argument('--parser', choices=('bs4', 'lxml', 'compare'), default='compare')
    command.add_argument('--output', type=Path, default=Path('teachers.csv'))
    command.add_argument('--resume', action='store_true', help='Продолжить выгрузку из CSV и JSON')
    args = command.parse_args()
    if args.profiles < -1 or args.delay < 1:
        command.error('Интервал должен быть не меньше 1 секунды, а число профилей не меньше -1.')

    primary = LxmlParser if args.parser == 'lxml' else BeautifulSoupParser
    atlas = Atlas(args.delay)
    people, inspected = {}, {}
    stats = {'parser': args.parser, 'pages': {}, 'profiles_checked': 0, 'work_emails': 0, 'phones': 0}
    first_page = 1
    if args.resume:
        people, inspected, stats, first_page = resume_from(args.output, args.parser, args.last_page)
    try:
        for page in range(first_page, args.last_page + 1):
            document = atlas.fetch(BASE + f'/teachers?page={page}')
            links = primary.listing(document)
            if args.parser == 'compare' and links != LxmlParser.listing(document):
                raise ValueError(f'Результаты парсеров различаются на странице {page}')
            stats['pages'][page] = {'profiles': len(links), 'new': len(links.keys() - people.keys())}
            people.update(links)
            print(f'Страница {page}: {stats["pages"][page]}', flush=True)
        pending = (url for url in people if url not in inspected)
        profiles = pending if args.profiles == -1 else islice(pending, max(0, args.profiles - len(inspected)))
        for url in profiles:
            document = atlas.fetch(url)
            record = primary.profile(document)
            if args.parser == 'compare' and record != LxmlParser.profile(document):
                raise ValueError(f'Результаты парсеров различаются для {urlsplit(url).path}')
            inspected[url] = record
    finally:
        write_csv(args.output, people, inspected)
        stats.update(profiles_total=len(people), profiles_checked=len(inspected),
                     work_emails=sum(bool(value[0]) for value in inspected.values()),
                     phones=sum(bool(value[1]) for value in inspected.values()))
        args.output.with_suffix('.json').write_text(json.dumps(stats, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


if __name__ == '__main__':
    main()
