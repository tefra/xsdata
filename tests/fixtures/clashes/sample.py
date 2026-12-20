from tests.fixtures.clashes.models import Item
from tests.fixtures.clashes.models import Member
from tests.fixtures.clashes.models import Root


obj = Root(
    anonymous=1,
    typed='a',
    item=Item(
        x=2,
        y=3
    ),
    member=Member(
        x=4
    )
)
