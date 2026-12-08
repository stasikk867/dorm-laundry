workspace "DormLaundry" "Booking of washing machines in a dormitory." {

    model {
        resident = person "Resident" "Wants to wash clothes without queueing for a machine"
        manager = person "Manager" "Keeps the machines of the laundry rooms in working order"

        dormLaundry = softwareSystem "DormLaundry" "Bookings and repairs of the washing machines in one dormitory" {
            webApp = container "Web App" "Pages for residents and the manager" "HTML, JavaScript" "Browser"
            api = container "API" "Business rules and the REST API" "Python"
            database = container "Database" "Machines, repairs, bookings, people, messages to send" "SQLite" "Database"
        }

        messengerService = softwareSystem "Messenger Service" "Delivers messages to the residents' phones" "External"

        resident -> webApp "Books and uses machines with"
        manager -> webApp "Closes and reopens machines with"
        webApp -> api "Calls" "JSON/HTTP"
        api -> database "Reads and writes" "SQL"
        api -> messengerService "Sends messages to residents through" "HTTPS"
    }

    views {
        systemContext dormLaundry "context" {
            include *
            autolayout tb
        }
        container dormLaundry "containers" {
            include *
            autolayout tb
        }
        styles {
            element "Person" {
                shape Person
                background #08427b
                color #ffffff
            }
            element "Software System" {
                background #1168bd
                color #ffffff
            }
            element "External" {
                background #8a8a8a
                color #ffffff
            }
            element "Container" {
                background #438dd5
                color #ffffff
            }
            element "Database" {
                shape Cylinder
            }
            element "Browser" {
                shape WebBrowser
            }
        }
    }
}
