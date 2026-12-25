# Guardrail eval console in R Shiny.
# Run from the repo root: shiny::runApp("r")

library(shiny)

csv_path <- ".demo-output/results.csv"

ui <- page_sidebar(
  title = "Guardrail evals (R)",
  sidebar = sidebar(
    selectInput("severity", "Severity", choices = c("all", "info", "warn", "block")),
    helpText("Reads .demo-output/results.csv.")
  ),
  tableOutput("cases")
)

server <- function(input, output, session) {
  output$cases <- renderTable({
    if (!file.exists(csv_path)) {
      return(data.frame(note = "run --csv first"))
    }
    rows <- read.csv(csv_path, stringsAsFactors = FALSE)
    if (!identical(input$severity, "all") && "severity" %in% names(rows)) {
      rows <- rows[rows$severity == input$severity, , drop = FALSE]
    }
    rows
  })
}

shinyApp(ui, server)
