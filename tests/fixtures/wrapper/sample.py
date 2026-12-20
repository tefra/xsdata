from tests.fixtures.wrapper.models import Charlie
from tests.fixtures.wrapper.models import Wrapper


obj = Wrapper(
    alphas='ααα',
    bravos=[
        1,
        2,
    ],
    charlies=[
        Charlie(
            value='δδδ',
            lang='en'
        ),
        Charlie(
            value='eee',
            lang='en'
        ),
    ]
)
