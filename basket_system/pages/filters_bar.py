"""The filters, used by the Records, Statistics and Item links pages.

FiltersBar draws two things a page places: a Filters button for the
page's title row, which opens the filter fields, and a row of chips
under the title, one for each filter applied, each removing just its
own filter (build log entries 184 and 185). It checks the fields with
InputValidator and keeps the chosen Filter in the session, so all
three pages follow it.
"""

from datetime import datetime

import streamlit as st

from basket_system.basket_repository import BasketRepositoryError
from basket_system.database_manager import DatabaseManagerError
from basket_system.filter import Filter
from basket_system.input_validator import InputValidator
from basket_system.pages.screen_part import ScreenPart


class FiltersBar(ScreenPart):
    """Draws the Filters button and chips and keeps the chosen Filter."""

    def __init__(self, activity_logger, report_exporter, input_validator,
                 basket_repository):
        """Remember the validator and the repository the filters ask."""
        super().__init__(activity_logger, report_exporter)
        self._input_validator = input_validator
        self._basket_repository = basket_repository

    def button(self):
        """Show the Filters button, with how many filters are applied,
        and apply the fields' choices when asked. Meant for the page's
        title row."""
        current = st.session_state["filter"]
        key = "filters_" + str(st.session_state["filters_version"]) + "_"
        any_choice = "Any"

        label = "Filters"
        if not current.is_empty():
            label = "Filters (" + str(len(current.parts())) + ")"

        try:
            item_names = self._basket_repository.item_names()
            years = self._basket_repository.years()
        except (BasketRepositoryError, DatabaseManagerError):
            # The page reads the same database and shows the error
            # itself; saying it here as well would show it twice.
            return
        item_choices = [any_choice] + item_names
        year_choices = [any_choice]
        for year in years:
            year_choices.append(str(year))
        # An applied item or year that is no longer in any basket (after
        # a delete, a reset or an upload) stays a choice, so the field
        # shows it and pressing Apply does not drop it without a word.
        if current.item is not None and current.item not in item_choices:
            item_choices.append(current.item)
        if (current.year is not None
                and str(current.year) not in year_choices):
            year_choices.append(str(current.year))
        month_choices = [any_choice] + Filter.MONTHS

        # Each field starts at what is applied now. Records and
        # Statistics share the filters, and a page's fields start afresh
        # when the user comes to it, so without this a field could look
        # empty while its filter is still applied.
        member_start = ""
        if current.member_number is not None:
            member_start = str(current.member_number)
        item_start = 0
        if current.item in item_choices:
            item_start = item_choices.index(current.item)
        month_start = 0
        if current.month is not None:
            month_start = current.month
        year_start = 0
        if str(current.year) in year_choices:
            year_start = year_choices.index(str(current.year))

        # A form, so the choices are sent together when a button is
        # pressed and not one at a time as they are typed.
        with st.popover(label, icon=":material/filter_list:"), \
                st.form(key + "form", border=False):
            first_row = st.columns(4)
            member_text = first_row[0].text_input(
                "Member number", value=member_start, placeholder=any_choice,
                key=key + "member",
            )
            item_choice = first_row[1].selectbox(
                "Item", item_choices, index=item_start, key=key + "item"
            )
            month_choice = first_row[2].selectbox(
                "Month", month_choices, index=month_start, key=key + "month"
            )
            year_choice = first_row[3].selectbox(
                "Year", year_choices, index=year_start, key=key + "year"
            )

            second_row = st.columns(4)
            date_from = second_row[0].date_input(
                "Date from", value=self._picker_date(current.date_from),
                format="YYYY-MM-DD",
                min_value=InputValidator.EARLIEST_DATE, max_value="today",
                key=key + "from",
            )
            date_to = second_row[1].date_input(
                "Date to", value=self._picker_date(current.date_to),
                format="YYYY-MM-DD",
                min_value=InputValidator.EARLIEST_DATE, max_value="today",
                key=key + "to",
            )
            smallest = second_row[2].number_input(
                "Smallest basket", value=current.smallest_basket,
                min_value=1, step=1,
                placeholder=any_choice, key=key + "smallest",
            )
            largest = second_row[3].number_input(
                "Largest basket", value=current.largest_basket,
                min_value=1, step=1,
                placeholder=any_choice, key=key + "largest",
            )

            with st.container(horizontal=True, horizontal_alignment="right"):
                clear = st.form_submit_button(
                    "Clear filters", width="content"
                )
                apply = st.form_submit_button(
                    "Apply", type="primary", width="content"
                )

            if clear:
                # New keys give every field back its empty starting value.
                self._use(Filter())

            if apply:
                problems = []

                member_number = None
                if member_text.strip() != "":
                    reason = self._input_validator.check_member_number(
                        member_text
                    )
                    if reason is None:
                        member_number = int(member_text.strip())
                    else:
                        problems.append(reason)

                from_text = self._stored_date(date_from)
                to_text = self._stored_date(date_to)
                reason = self._input_validator.check_date_order(
                    from_text, to_text
                )
                if reason is not None:
                    problems.append(reason)
                reason = self._input_validator.check_basket_sizes(
                    smallest, largest
                )
                if reason is not None:
                    problems.append(reason)

                if len(problems) > 0:
                    # Shown under the title by chips(), where they stay
                    # in view when the drop-down closes.
                    st.session_state["filter_problems"] = problems
                    return

                item = None
                if item_choice != any_choice:
                    item = item_choice
                month = None
                if month_choice != any_choice:
                    month = Filter.MONTHS.index(month_choice) + 1
                year = None
                if year_choice != any_choice:
                    year = int(year_choice)

                st.session_state["filter"] = Filter(
                    member_number=member_number, item=item,
                    date_from=from_text, date_to=to_text, month=month,
                    year=year, smallest_basket=smallest,
                    largest_basket=largest,
                )
                st.session_state["table_version"] += 1
                st.rerun()

    def chips(self):
        """Show a chip for each filter applied, under the page's title.

        Pressing a chip's cross takes away just that filter; Clear all
        appears when two or more are applied. Any reason the last
        Apply was refused is shown here too. Shows nothing when there
        is nothing to say.
        """
        for problem in st.session_state["filter_problems"]:
            st.error(self._plain(problem))
        st.session_state["filter_problems"] = []

        current = st.session_state["filter"]
        parts = current.parts()
        if len(parts) == 0:
            return
        key = "filters_" + str(st.session_state["filters_version"]) + "_"
        with st.container(horizontal=True):
            for name, label in parts:
                if st.button(self._plain(label), icon=":material/close:",
                             key=key + "chip_" + name,
                             help="Take this filter away"):
                    self._use(current.without(name))
            if len(parts) >= 2:
                if st.button("Clear all", type="tertiary",
                             key=key + "chip_clear"):
                    self._use(Filter())

    def _use(self, chosen):
        """Apply chosen as the filter and draw the page again, with the
        fields starting from it and no basket selected."""
        st.session_state["filter"] = chosen
        st.session_state["filters_version"] += 1
        st.session_state["table_version"] += 1
        st.rerun()

    def _picker_date(self, text):
        """Return YYYY-MM-DD text as a date for a date picker, or None."""
        if text is None:
            return None
        return datetime.strptime(text, self.STORED_DATE).date()
