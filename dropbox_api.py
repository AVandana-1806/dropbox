Configuration:
  Properties:
    Property:
      - name: "logPattern"                                   # how each line looks
        value: "[%d] %p %X{connector.context}%m (%c:%L)%n"   # time, level, connector/task, message, class:line
  Appenders:
    Console:                                                 # the only output: stdout -> CloudWatch
      name: STDOUT
      PatternLayout:
        pattern: "${logPattern}"
  Loggers:
    Root:                                                    # default for everything
      level: INFO
      AppenderRef:
        - ref: STDOUT
    Logger:
      - name: org.reflections                                # a noisy library during plugin scanning
        level: ERROR
