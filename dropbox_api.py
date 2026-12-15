  PipelineUnhealthyAlarm:
    Type: AWS::CloudWatch::CompositeAlarm
    Properties:
      AlarmName: !Sub "${AWS::StackName}-PIPELINE-UNHEALTHY"
      AlarmDescription: Page on this one; the individual alarms below say which part broke
      AlarmRule: !Sub
        - "ALARM(${A}) OR ALARM(${B}) OR ALARM(${C}) OR ALARM(${D}) OR ALARM(${E})"
        - A: !Ref TransformErrorBurstAlarm
          B: !Ref TransformThrottleAlarm
          C: !Ref SplunkDeliveryFailureAlarm
          D: !Ref SilentGapAlarm
          E: !Ref ReplayNotRunningAlarm
      ActionsEnabled: true
      AlarmActions: [!Ref FailureTopic]
