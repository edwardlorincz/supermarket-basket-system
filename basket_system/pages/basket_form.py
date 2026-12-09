"""The form for adding a basket or updating one, on the Records page.

BasketForm opens the pop-up, checks every value with InputValidator,
asks before saving over another basket, and saves through the
BasketRepository.
"""

from datetime import datetime

import streamlit as st

from basket_system.activity_logger import ActivityLoggerError
from basket_system.basket_repository import BasketRepositoryError
from basket_system.database_manager import DatabaseManagerError
from basket_system.input_validator import InputValidator
from basket_system.pages.screen_part import ScreenPart


class BasketForm(ScreenPart):
    """The add and update form, its checks and its saving."""

    def __init__(self, activity_logger, report_exporter, input_validator,
                 data_cleaner, basket_repository):
        """Remember the validator, cleaner and repository the form asks."""
        super().__init__(activity_logger, report_exporter)
        self._input_validator = input_validator
        self._data_cleaner = data_cleaner
        self._basket_repository = basket_repository

    def open(self, basket):
        """Open the form: empty to add a basket, filled in to update one."""
        title, code = self._prepare(basket)
        ask = st.dialog(title)(self._basket_form)
        ask(code)

    def _prepare(self, basket):
        """Set the form up in the session: empty to add a basket, filled
        in with basket to update it. Returns the pop-up's title and the
        basket's code (None when adding).

        Kept apart from open() so the tests can set the form up once and
        then draw it as often as the pop-up would be redrawn.
        """
        # Each item line has a number; the form remembers which exist.
        if basket is None:
            title = "Add basket"
            code = None
            st.session_state["form_version"] += 1
            st.session_state["form_lines"] = [0]
        else:
            title = "Update basket " + basket["basket_code"]
            code = basket["basket_code"]
            items = []
            for line in basket["items"]:
                items.append((line["item"], line["quantity"]))
            self._fill(basket["member_number"], basket["date"], items)

        st.session_state["form_waiting"] = None
        return title, code

    def _fill(self, member_number, date_text, items):
        """Put a basket's values in the form's fields.

        items is a list of (name, quantity). The fields get new keys
        (a new form_version), so each starts from the value given here
        and not from what it held before.
        """
        version = st.session_state["form_version"] + 1
        st.session_state["form_version"] = version
        key = "form_" + str(version) + "_"
        st.session_state[key + "member"] = str(member_number)
        st.session_state[key + "date"] = datetime.strptime(
            date_text, self.STORED_DATE
        )
        line_numbers = []
        for number in range(len(items)):
            name, quantity = items[number]
            st.session_state[key + "item_" + str(number)] = name
            st.session_state[key + "quantity_" + str(number)] = quantity
            line_numbers.append(number)
        st.session_state["form_lines"] = line_numbers

    def _basket_form(self, basket_code):
        """The Add / Update form. basket_code is None when adding."""
        key = "form_" + str(st.session_state["form_version"]) + "_"

        # A basket with a new item waits here for the user to confirm.
        waiting = st.session_state["form_waiting"]
        if waiting is not None:
            new_names = self._plain('", "'.join(waiting["new_names"]))
            if len(waiting["new_names"]) == 1:
                st.warning('This adds a new item: "' + new_names + '"')
            else:
                st.warning('This adds new items: "' + new_names + '"')
            confirm_column, back_column = st.columns(2)
            if confirm_column.button(
                "Confirm", type="primary", width="stretch"
            ):
                self._save_basket(basket_code, waiting)
            if back_column.button("Go back", width="stretch"):
                # The fields were not drawn while the warning was shown,
                # and Streamlit forgets the value of a field that is
                # not drawn, so they are filled in again from the
                # basket that was waiting.
                self._fill(waiting["member_number"], waiting["date"],
                           waiting["items"])
                st.session_state["form_waiting"] = None
                st.rerun(scope="fragment")
            return

        member_text = st.text_input("Member number", key=key + "member")
        if key + "date" in st.session_state:
            chosen_date = st.date_input(
                "Date", format="YYYY-MM-DD",
                min_value=InputValidator.EARLIEST_DATE, max_value="today",
                key=key + "date",
            )
        else:
            chosen_date = st.date_input(
                "Date", value=None, format="YYYY-MM-DD",
                min_value=InputValidator.EARLIEST_DATE, max_value="today",
                key=key + "date",
            )

        st.html('<div class="bi-form-l">Items and quantities</div>')
        line_numbers = st.session_state["form_lines"]
        try:
            item_names = self._basket_repository.item_names()
            st.session_state["form_item_names"] = item_names
        except (BasketRepositoryError, DatabaseManagerError) as error:
            st.error(self._plain(str(error)))
            # The form is still drawn, with the choices it last had:
            # Streamlit forgets the value of a field that is not drawn,
            # so stopping here would empty the lines.
            item_names = st.session_state.get("form_item_names", [])
        entered = []
        for number in line_numbers:
            item_key = key + "item_" + str(number)
            quantity_key = key + "quantity_" + str(number)
            if quantity_key not in st.session_state:
                st.session_state[quantity_key] = 1
            # Streamlit treats an item field whose choices have changed
            # as a new field and would start it empty: after a read
            # error, or once a new item has been saved. Storing the
            # value again here makes it the field's value whatever the
            # choices are.
            if item_key in st.session_state:
                st.session_state[item_key] = st.session_state[item_key]

            columns = st.columns([6, 3, 1], vertical_alignment="bottom")
            name = columns[0].selectbox(
                "Item", item_names, index=None,
                placeholder="Choose or type an item",
                accept_new_options=True, key=item_key,
                label_visibility="collapsed",
            )
            quantity = columns[1].number_input(
                "Quantity", min_value=InputValidator.QUANTITY_MIN,
                max_value=InputValidator.QUANTITY_MAX, step=1,
                key=quantity_key,
                label_visibility="collapsed",
            )
            if columns[2].button(
                "", icon=":material/close:", key=key + "remove_" + str(number),
                disabled=(len(line_numbers) == 1), help="Remove this item",
            ):
                line_numbers.remove(number)
                st.rerun(scope="fragment")
            entered.append((name, quantity))

        if st.button("Add another item", icon=":material/add:",
                     type="tertiary", key=key + "add_line"):
            line_numbers.append(max(line_numbers) + 1)
            st.rerun(scope="fragment")
        st.caption("Quantity " + str(InputValidator.QUANTITY_MIN) + " to "
                   + str(InputValidator.QUANTITY_MAX) + ". Typing a name not "
                   "in the list adds a new item, after you confirm.")

        with st.container(horizontal=True, gap="small"):
            if st.button("Save", type="primary", key=key + "save"):
                self._check_and_save(
                    basket_code, member_text, chosen_date, entered
                )
            if st.button("Cancel", key=key + "cancel"):
                # Closes the form on the Records page's side panel too.
                st.session_state["records_form"] = None
                st.rerun()

    def _check_and_save(self, basket_code, member_text, chosen_date,
                        entered):
        """Check what was typed in the form; save it if every value is valid.

        A problem is shown in the form and nothing is saved. A basket
        with an item the system has not seen waits for confirmation.
        An item the database still holds but no basket uses is not
        counted as new.
        """
        problems = []
        try:
            known_names = self._basket_repository.item_names(
                include_unused=True)
        except (BasketRepositoryError, DatabaseManagerError) as error:
            st.error(self._plain(str(error)))
            return

        reason = self._input_validator.check_member_number(member_text)
        if reason is not None:
            problems.append(reason)

        if chosen_date is None:
            # The date field gives nothing both when it is empty and
            # when a typed date is outside the range it allows.
            problems.append(
                "Date must be chosen, from "
                + InputValidator.EARLIEST_DATE + " to today")
        else:
            date_text = self._stored_date(chosen_date)
            reason = self._input_validator.check_date(
                date_text, self.STORED_DATE
            )
            if reason is not None:
                problems.append(reason)

        items = []
        new_names = []
        for name, quantity in entered:
            if name is None:
                name = ""
            # The same tidying the dataset file gets.
            name = self._data_cleaner.tidy_item_name(name)
            reason = self._input_validator.check_item_name(name)
            if reason is not None:
                problems.append(reason)
                continue
            items.append((name, int(quantity)))
            if name not in known_names and name not in new_names:
                new_names.append(name)

        # The same item on two lines is saved as one line, so the
        # quantities added together must keep to the limit too.
        totals = {}
        for name, quantity in items:
            totals[name] = totals.get(name, 0) + quantity
        for name in totals:
            reason = self._input_validator.check_quantity(totals[name])
            if reason is not None:
                problems.append(reason + " (" + name + ")")

        if len(problems) > 0:
            for problem in problems:
                st.error(self._plain(problem))
            return

        basket = {
            "member_number": int(member_text.strip()),
            "date": date_text,
            "items": items,
            "new_names": new_names,
        }
        if len(new_names) > 0:
            st.session_state["form_waiting"] = basket
            st.rerun(scope="fragment")
        self._save_basket(basket_code, basket)

    def _save_basket(self, basket_code, basket):
        """Save the checked basket: a new one, or a change to basket_code."""
        if basket_code is None:
            notice = "The basket was added."
        else:
            notice = "Basket " + basket_code + " was updated."
        try:
            if basket_code is None:
                self._basket_repository.add_basket(
                    basket["member_number"], basket["date"], basket["items"]
                )
            else:
                self._basket_repository.update_basket(
                    basket_code, basket["member_number"], basket["date"],
                    basket["items"],
                )
        except (BasketRepositoryError, DatabaseManagerError) as error:
            st.error(self._plain(str(error)))
            return
        except ActivityLoggerError as error:
            # The basket is saved; only the log line is missing.
            notice = notice + " " + str(error) + "."
            self._log_failed(error)
        self._basket_was_changed(notice)
