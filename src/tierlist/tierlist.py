"""A Python file with Tierlist configurations."""
import os
import time

from PIL import Image, ImageDraw, ImageFont
from helper import TIER_DICT, TIER_COLOUR_HEX_DICT, TIERLIST_IMAGE_NAME, TIERLIST_IMAGE_NAME_WITH_YEAR_TAG, TIERLIST_IMAGE_NAME_WITH_YEAR_FIRST_VISITED_TAG

DEFAULT_WIDTH = 200
DEFAULT_GAP = 20
DEFAULT_FONT = "arialbd.ttf"
DEFAULT_FONT_DIR = "./assets/arialbd.ttf"
FONT_SIZE = 50
GAPS_BETWEEN_RESTAURANTS = 10
TAG_LARGE_SIZE_MULTIPLIER = 5  # Tag's height will be 1/5 of the logo's height
TAG_SMALL_SIZE_MULTIPLIER = 7  # Tag's height will be 1/7 of the logo's height

DEBUG = False


def _get_num_rows_per_tier(tier_dict: dict, num_rows: int) -> dict:
    """Get the number of rows per tier, given a tier dict and logos-per-row count."""
    if DEBUG:
        start = time.time()
    tier_num_rows = {}
    for k in tier_dict:
        if len(tier_dict[k]) % num_rows == 0:
            tier_num_rows[k] = len(tier_dict[k]) // num_rows
        else:
            tier_num_rows[k] = len(tier_dict[k]) // num_rows + 1
    if DEBUG:
        end = time.time()
        print(f"Time taken for _get_num_rows_per_tier({num_rows}): {end - start} seconds")
    return tier_num_rows


def get_num_rows_per_tier(num_rows: int = None, tier_dict: dict = None) -> dict:
    """Get the number of rows per tier for the default tier_dict.

    For backwards compatibility, when called with no arguments this uses
    the module-level default TIER_DICT. Pass an explicit tier_dict to
    compute layout for arbitrary data.
    """
    if tier_dict is None:
        tier_dict = TIER_DICT
    if num_rows is None:
        num_rows = NUM_LOGOS_PER_ROW
    return _get_num_rows_per_tier(tier_dict, num_rows)


def evaluate_num_logos_per_row(min_val: int = 17, threshold: int = 10, tier_dict: dict = None) -> int:
    """Evaluate the ideal number of logos per row, such that
    the ratio between the width and height is closest to the golden ratio.

    When tier_dict is None, uses the module-level default TIER_DICT.
    """
    if tier_dict is None:
        tier_dict = TIER_DICT
    if DEBUG:
        start = time.time()
    min_difference = 100
    num_logos_per_row = 0
    for i in range(min_val, min_val + threshold):
        tier_num_rows = _get_num_rows_per_tier(tier_dict, i)
        total_width = DEFAULT_WIDTH * (i + 1) + GAPS_BETWEEN_RESTAURANTS * (i - 1) + \
                      DEFAULT_GAP * 3
        total_height = sum(tier_num_rows[tier] * DEFAULT_WIDTH + \
                           GAPS_BETWEEN_RESTAURANTS * (tier_num_rows[tier] - 1) \
                           for tier in tier_num_rows) + DEFAULT_GAP * (len(tier_num_rows) + 1)
        current_diff = abs(total_width / total_height - 1.618)
        if current_diff < min_difference:
            min_difference = current_diff
            num_logos_per_row = i
    if DEBUG:
        end = time.time()
        print(f"Time taken for evaluate_num_logos_per_row({min_val}, {threshold}): {end - start} seconds")
    return num_logos_per_row


NUM_LOGOS_PER_ROW = evaluate_num_logos_per_row()
BACKGROUND_WIDTH = DEFAULT_WIDTH * NUM_LOGOS_PER_ROW + GAPS_BETWEEN_RESTAURANTS * (NUM_LOGOS_PER_ROW - 1)
BACKGROUND_COLOUR = (26, 26, 26)
TIER_NUM_ROWS = _get_num_rows_per_tier(TIER_DICT, NUM_LOGOS_PER_ROW)


def make_tier_indicator(tier):
    """A tier indicator is a square of 100 x 100 pixels, with the text centered"""
    if DEBUG:
        start = time.time()
    color = TIER_COLOUR_HEX_DICT[tier]
    image_width, image_height = DEFAULT_WIDTH, \
        max(DEFAULT_WIDTH, DEFAULT_WIDTH * TIER_NUM_ROWS[tier] + GAPS_BETWEEN_RESTAURANTS * (TIER_NUM_ROWS[tier] - 1))
    img = Image.new('RGB', (image_width, image_height), color)
    draw = ImageDraw.Draw(img)
    try:
        font = ImageFont.truetype(DEFAULT_FONT, FONT_SIZE)
    except OSError:
        font = ImageFont.truetype(DEFAULT_FONT_DIR, FONT_SIZE)
    left, top, right, bottom = draw.textbbox((0, 0), tier, font=font)
    w, h = right - left, bottom - top
    draw.text(((image_width - w) / 2, (image_height - h) / 2 - 4), tier, font=font, fill=(0, 0, 0))
    if DEBUG:
        end = time.time()
        print(f"Time taken for make_tier_indicator({tier}): {end - start} seconds")
    return img


def make_tier_background(tier):
    """A tier background is a rectangle which can be extended to the right
    color: (26, 26, 26))"""
    if DEBUG:
        start = time.time()
    background_width, background_height = BACKGROUND_WIDTH, \
        max(DEFAULT_WIDTH, DEFAULT_WIDTH * TIER_NUM_ROWS[tier] + GAPS_BETWEEN_RESTAURANTS * (TIER_NUM_ROWS[tier] - 1))
    img = Image.new('RGB', (background_width, background_height), BACKGROUND_COLOUR)
    if DEBUG:
        end = time.time()
        print(f"Time taken for make_tier_background({tier}): {end - start} seconds")
    return img


def _resize_tag_image(filepath: str, small: bool = False):
    """Given the file path, opens the tag image and resizes accordingly for better usability.
    
    By default, it will resize it to a larger sized tag, unless specified by the `small` parameter.
    """
    if DEBUG:
        start = time.time()
    img = Image.open(filepath)
    width, height = img.size
    size_multiplier = TAG_LARGE_SIZE_MULTIPLIER
    if small:
        size_multiplier = TAG_SMALL_SIZE_MULTIPLIER
    img = img.resize((int(width * DEFAULT_WIDTH / (height * size_multiplier)), int(DEFAULT_WIDTH / size_multiplier)))
    if DEBUG:
        end = time.time()
        print(f"Time taken for _resize_tag_image({filepath}, {small}): {end - start} seconds")
    return img

TAGS_BASE_PATH = "assets/png/"
def _make_tags_image_dict():
    """Creates a tags image dictionary with the following attributes:
    
        - Price tags denoted by 1-4.png (never resized)
        - Year tags denoted by 2022-...png (small size by default for alternative tierlist image)
        - Vegan tag denoted by Vegan.png ("vegan_small" if year tags present, "vegan_large" otherwise)
    """
    if DEBUG:
        start = time.time()
    tags_image_dict = {}
    png_names = os.listdir(TAGS_BASE_PATH)
    for name in png_names:
        if name.endswith(".png"):
            filepath, head = TAGS_BASE_PATH + name, name[:-4]
            if head == "year_background" or head == "year_background_highlighted":
                pass
            elif head == "Vegan":
                tags_image_dict["vegan_large"] = _resize_tag_image(filepath)
                tags_image_dict["vegan_small"] = _resize_tag_image(filepath, small=True)
            elif head in ("1", "2", "3", "4"):
                # Price tag
                tags_image_dict[head] = _resize_tag_image(filepath)
            else:
                # Year tag (normal and highlighted)
                tags_image_dict[head] = _resize_tag_image(filepath, small=True)
    if DEBUG:
        end = time.time()
        print(f"Time taken for _make_tags_image_dict(): {end - start} seconds")
    return tags_image_dict
TAGS_IMAGE_DICT = _make_tags_image_dict()


def make_tier_restaurants(tier, with_year_tag: bool = False, with_year_first_visited_tag: bool = False):
    """Make a tier image"""
    if DEBUG:
        start = time.time()
    tier_img = make_tier_background(tier)
    restaurants = []
    for restaurant_name in TIER_DICT[tier]:
        restaurant_info = TIER_DICT[tier][restaurant_name]
        restaurant_logo, price, is_vegan, is_year, is_year_first_visited = (restaurant_info["path_to_logo_image"],
                                                     restaurant_info["price"],
                                                     restaurant_info.get("vegan", False),
                                                     restaurant_info["year"],
                                                     restaurant_info["year_first_visited"])
        highlighted = restaurant_info.get("highlighted", False)
        # get the image of the restaurant
        logo_img, price_img, is_year_img, is_year_first_visited_img = (Image.open(restaurant_logo),
                                                                                     TAGS_IMAGE_DICT[str(price)],
                                                                                     TAGS_IMAGE_DICT[str(is_year)],
                                                                                     TAGS_IMAGE_DICT[str(is_year_first_visited)])
        # If the year is different from the year first visited, the place has been revisited
        # Highlight the year tag only when with_year_tag is True
        if (highlighted or is_year != is_year_first_visited) and with_year_tag:
            is_year_img = TAGS_IMAGE_DICT[str(is_year) + "_highlighted"]
        # get the width and height of the restaurant's logo
        width, height = logo_img.size
        # resize the logo, preserving the aspect ratio, so that the height is 100 pixels
        # TODO: resizing is expensive over hundreds of iterations, maybe store in db?
        logo_img = logo_img.resize((int(width * DEFAULT_WIDTH / height), DEFAULT_WIDTH))
        logo_img.paste(price_img, (logo_img.size[0] - price_img.size[0], 0), price_img)
        if is_vegan:
            is_vegan_img = TAGS_IMAGE_DICT["vegan_large"]
            if with_year_tag or with_year_first_visited_tag:
                # If either year tag is present, make the vegan tag smaller
                is_vegan_img = TAGS_IMAGE_DICT["vegan_small"]
            logo_img.paste(is_vegan_img, (logo_img.size[0] - is_vegan_img.size[0],
                                          logo_img.size[1] - is_vegan_img.size[1]),
                           is_vegan_img)

        if with_year_tag:
            logo_img.paste(is_year_img, (0, 0), is_year_img)
        elif with_year_first_visited_tag:
            logo_img.paste(is_year_first_visited_img, (0, 0), is_year_first_visited_img)

        # append the logo to the list of restaurants
        restaurants.append(logo_img)
    # paste the restaurants into the tier image, with a gap between each
    x_offset, y_offset = 0, 0
    for restaurant_logo in restaurants:
        restaurant_width, restaurant_height = restaurant_logo.size
        if x_offset + restaurant_width > BACKGROUND_WIDTH:
            x_offset = 0
            y_offset += restaurant_height + GAPS_BETWEEN_RESTAURANTS
        tier_img.paste(restaurant_logo, (x_offset, y_offset))
        x_offset += restaurant_logo.size[0] + GAPS_BETWEEN_RESTAURANTS
    if DEBUG:
        end = time.time()
        print(f"Time taken for make_tier_restaurants({tier}, {with_year_tag}, {with_year_first_visited_tag}): {end - start} seconds")
    return tier_img


def make_one_complete_tier(tier, with_year_tag: bool = False, with_year_first_visited_tag: bool = False):
    """Make a tier image"""
    if DEBUG:
        start = time.time()
    tier_indicator = make_tier_indicator(tier)
    tier_restaurants = make_tier_restaurants(tier, with_year_tag=with_year_tag, with_year_first_visited_tag=with_year_first_visited_tag)
    tier_img = Image.new('RGB', (tier_indicator.size[0] + tier_restaurants.size[0] + DEFAULT_GAP,
                                 max(DEFAULT_WIDTH, DEFAULT_WIDTH * TIER_NUM_ROWS[tier] +
                                 GAPS_BETWEEN_RESTAURANTS * (TIER_NUM_ROWS[tier] - 1))), (0, 0, 0))
    tier_img.paste(tier_indicator, (0, 0))
    tier_img.paste(tier_restaurants, (tier_indicator.size[0] + DEFAULT_GAP, 0))
    if DEBUG:
        end = time.time()
        print(f"Time taken for make_one_complete_tier({tier}, {with_year_tag}, {with_year_first_visited_tag}): {end - start} seconds")
    return tier_img


def _layout_for_dict(tier_dict: dict):
    """Compute layout constants for an arbitrary tier dict.

    Returns (num_logos_per_row, background_width, tier_num_rows).
    """
    num_logos_per_row = evaluate_num_logos_per_row(tier_dict=tier_dict)
    background_width = DEFAULT_WIDTH * num_logos_per_row + GAPS_BETWEEN_RESTAURANTS * (num_logos_per_row - 1)
    tier_num_rows = _get_num_rows_per_tier(tier_dict, num_logos_per_row)
    return num_logos_per_row, background_width, tier_num_rows


def _make_one_complete_tier_for(tier, tier_num_rows, background_width,
                                with_year_tag: bool = False,
                                with_year_first_visited_tag: bool = False):
    """Build one complete tier image using the given layout constants."""
    tier_indicator = make_tier_indicator(tier)
    tier_restaurants = make_tier_restaurants(tier,
                                             with_year_tag=with_year_tag,
                                             with_year_first_visited_tag=with_year_first_visited_tag)
    tier_img = Image.new(
        'RGB',
        (tier_indicator.size[0] + tier_restaurants.size[0] + DEFAULT_GAP,
         max(DEFAULT_WIDTH,
             DEFAULT_WIDTH * tier_num_rows[tier]
             + GAPS_BETWEEN_RESTAURANTS * (tier_num_rows[tier] - 1))),
        (0, 0, 0))
    tier_img.paste(tier_indicator, (0, 0))
    tier_img.paste(tier_restaurants, (tier_indicator.size[0] + DEFAULT_GAP, 0))
    return tier_img


def make_tierlist(with_year_tag: bool = False,
                  with_year_first_visited_tag: bool = False,
                  tier_dict: dict = None):
    """Make a tierlist image, with margins equal to DEFAULT_GAP.

    When tier_dict is None, uses the module-level default TIER_DICT (the
    normal script path). Pass an explicit dict to generate a tierlist for
    arbitrary data without mutating module globals.
    """
    if DEBUG:
        start = time.time()
    if with_year_tag and with_year_first_visited_tag:
        # This function should not be called with both year tag booleans set to True
        raise ValueError('make_tierlist should not be called with both year tag booleans set to True')
    if tier_dict is None:
        tier_dict = TIER_DICT
    num_logos_per_row, background_width, tier_num_rows = _layout_for_dict(tier_dict)
    # sum of num rows is the sum of tier_num_rows values + number of tiers where the value is 0 (round to 1)
    # we round to 1 because we want the (empty) tier to still show up
    sum_of_num_rows = sum(tier_num_rows.values()) + len(
        [tier for tier in tier_num_rows if tier_num_rows[tier] == 0])
    image_width, image_height = (
        DEFAULT_WIDTH + background_width + 3 * DEFAULT_GAP,
        sum_of_num_rows * DEFAULT_WIDTH
        + 8 * DEFAULT_GAP
        + (sum_of_num_rows - 7) * GAPS_BETWEEN_RESTAURANTS)
    tierlist = Image.new('RGB', (image_width, image_height), (0, 0, 0))
    y_offset = DEFAULT_GAP
    for tier in tier_dict:
        tier_img = _make_one_complete_tier_for(
            tier, tier_num_rows, background_width,
            with_year_tag=with_year_tag,
            with_year_first_visited_tag=with_year_first_visited_tag)
        tierlist.paste(tier_img, (DEFAULT_GAP, y_offset))
        y_offset += tier_img.size[1] + DEFAULT_GAP
    if DEBUG:
        end = time.time()
        print(f"Time taken for make_tierlist({with_year_tag}, {with_year_first_visited_tag}): {end - start} seconds")
    return tierlist



if __name__ == "__main__":
    print("Number of logos per row: {}".format(NUM_LOGOS_PER_ROW))
    print("""
    Did you recently change the rank of a restaurant? Make sure to update the "year" tag
    and specify "highlighted" option if re-ranked twice in the same year.
    Example:
        "year": 2025,
        "highlighted": true
    """)
    tierlist = make_tierlist()
    tierlist.save(TIERLIST_IMAGE_NAME)
    tierlist_with_year_tag = make_tierlist(with_year_tag=True)
    tierlist_with_year_tag.save(TIERLIST_IMAGE_NAME_WITH_YEAR_TAG)
    tierlist_with_year_first_visited_tag = make_tierlist(with_year_first_visited_tag=True)
    tierlist_with_year_first_visited_tag.save(TIERLIST_IMAGE_NAME_WITH_YEAR_FIRST_VISITED_TAG)
    if DEBUG:
        import cProfile
        import pstats
        cProfile.run("make_tierlist()", "profile")
        p = pstats.Stats("profile")
        # p.strip_dirs().sort_stats("time").print_stats()
        # p.strip_dirs().sort_stats("calls").print_stats()
        # p.strip_dirs().sort_stats("ncalls").print_stats()
        p.strip_dirs().sort_stats("cumtime").print_stats()
        os.remove("profile")
