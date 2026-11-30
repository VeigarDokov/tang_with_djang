"""Granice HR i EN bloka u Main.dc.html (blokovi mogu sadrzavati ugnijezdene sc-if, npr. prozore)."""
HR_OTV = '<sc-if value="{{ isHr }}"'
EN_OTV = '<sc-if value="{{ isEn }}"'


def hr_granice(s):
    a = s.index(HR_OTV)
    a2 = s.index('\n', a) + 1
    b = s.index('\n</sc-if>\n' + EN_OTV, a2)
    return a2, b


def en_granice(s):
    c = s.index(EN_OTV)
    c2 = s.index('\n', c) + 1
    x = s.index('\n</x-dc>', c2)
    d = s.rindex('\n</sc-if>', c2, x)
    return c2, d
