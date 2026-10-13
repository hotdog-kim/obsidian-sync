-- Reads today's events from Calendar.app across all subscribed calendars.
-- Output: tab-delimited fields per line: HH:MM<TAB>Calendar Name<TAB>Event Title<TAB>Location
-- Tab is used (not " | ") because pipes occasionally appear in event titles and
-- trimming whitespace then splitting on " | " loses the trailing field.
--
-- Note: Calendar.app must be subscribed to your Google Calendar for this to see
-- gcal events. Add via Calendar.app > Settings > Accounts > +.

on run
    set today_start to current date
    set hours of today_start to 0
    set minutes of today_start to 0
    set seconds of today_start to 0
    set today_end to today_start + (24 * 60 * 60)

    set TAB to ASCII character 9
    set output to ""

    tell application "Calendar"
        repeat with c in calendars
            try
                set cal_name to title of c
                set events_today to (every event of c whose start date is greater than or equal to today_start and start date is less than today_end)
                repeat with e in events_today
                    set ev_start to start date of e
                    set ev_title to summary of e
                    try
                        set ev_loc to location of e
                    on error
                        set ev_loc to ""
                    end try
                    if ev_loc is missing value then set ev_loc to ""

                    set h to hours of ev_start
                    set m to minutes of ev_start
                    set hh to text -2 thru -1 of ("0" & h)
                    set mm to text -2 thru -1 of ("0" & m)

                    set output to output & hh & ":" & mm & TAB & cal_name & TAB & ev_title & TAB & ev_loc & linefeed
                end repeat
            on error errMsg
                -- skip this calendar on any error
            end try
        end repeat
    end tell

    return output
end run
