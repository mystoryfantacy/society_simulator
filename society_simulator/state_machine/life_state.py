from .state_schema import StateMachineSchema, RootState

from .state_schema import State as S
from .state_schema import Transition as T

from .state_runtime import RuntimeContext

import random
import time

def make_edu_and_work_schema():
    schema = StateMachineSchema("EduAndWork", init_context={"count": 0})

    with RootState(schema=schema) as root:
        with S('Prepare', is_init=True) as s:
            s.on('@1y', target="Primary1", emit=['SCHOOL::go_to_primary'])

        with S('Primary1') as s:

            # def set_profession(ctx):
            #     ctx.vars['character'].profession = '学生'

            # s.on_entry = set_profession

            s.on('@1y', target="Primary2")

        with S('Primary2') as s:
            s.on('@1y', target="Primary3")

        with S('Primary3') as s:
            s.on('@1y', target="Primary4")

        with S('Primary4') as s:
            s.on('@1y', target="Primary5")

        with S('Primary5') as s:
            s.on('@1y', target="Primary6")

        with S('Primary6') as s:
            s.on('@1y', target="Junior1", emit=['SCHOOL::leave_primary'])

        with S('Junior1') as s:
            s.on('@1y', target="Junior2")

        with S('Junior2') as s:
            s.on('@1y', target="Junior3")

        with S('Junior3') as s:
            s.on('@1y', target="Senior1")

        with S('Senior1') as s:
            s.on('@1y', target="Senior2")

        with S('Senior2') as s:
            s.on('@1y', target="Senior3")

        with S('Senior3') as s:
            s.on('university@1y', target="University1") \
             .on('senior3@1y', target="Senior3") \
             .on('work@1y', target="Work")
            
        with S('University1') as s:
            s.on('@1y', target="University2")

        with S('University2') as s:
            s.on('@1y', target="University3")

        with S('University3') as s:
            s.on('@1y', target="University4")

        with S('University4') as s:
            s.on('@1y', target="Work")

        with S('Work') as s:

            def set_profession(ctx):
                ctx.vars['character'].profession = None

            s.on_entry = set_profession

            with S('WorkInit', is_init=True) as s:
                s.on('no_job@0', target="NoWork") \
                 .on('get_job@0', target="HasWork")


            with S('NoWork') as s:
                s.on('@1y', target="WorkInit")

            with S('HasWork') as s:               
                @S.set_method(s)
                def transition_probability(ctx):
                    w_resignation = 1
                    w_laidoff = 1
                    w_promotion = 1
                    w_work = 1

                    if ctx:
                        # do something
                        pass

                    return [
                        (T(event='resignation@1y', target="WorkInit"), w_resignation),
                        (T(event='laidoff@1y', target="WorkInit"), w_laidoff),
                        (T(event='promotion@1y', target="Promotion"), w_promotion),
                        (T(event='null@1y'), w_work),
                    ]

            with S('Promotion') as s:
                s.on('@0', target="HasWork")

        with S('Final') as s:
            s.on_entry = lambda ctx: print("Enter Final")
            s.final = True

    return schema

def make_life_schema():
    schema = StateMachineSchema("LifeStatus", init_context={'character': None})

    with RootState(schema=schema) as root:
        root.on('kill', target='Died', active=False)

        with S('Prepare', is_init=True) as s:
            s.on('@1y', target="Healthy", emit=['LIFE::get_born'])

        with S('Healthy') as s:
            @S.set_method(s)
            def transition_probability(ctx):
                w_null = 500
                w_ill_0 = 500
                w_ill_1 = 100
                w_ill_2 = 30
                w_ill_3 = 2
                w_died = 1

                vars = ctx.vars

                if vars:
                    assert 'character' in vars
                    c = vars['character']
                    if c.age >= 8:
                        w_ill_1 = 200
                    if c.age >= 12:
                        w_ill_2 = 50
                        w_died = 6
                    if c.age >= 15:
                        w_ill_3 = 20
                    if c.age >= 20:
                        w_died = 500

                return [
                    (T('null@1y'), w_null),
                    (T('ill_0@1y', target="WithIll"), w_ill_0),
                    (T('ill_1@1y', target="MinorIll"), w_ill_1),
                    (T('ill_2@1y', target="SeriousIll"), w_ill_2),
                    (T('ill_3@1y', target="TerminalIll"), w_ill_3),
                    (T('accident@1y', target="Died"), w_died),
                ]

        with S('WithIll') as s:
            @S.set_method(s)
            def transition_probability(ctx):
                w_null = 8
                w_healthy = 400
                w_ill_1 = 4
                w_ill_2 = 3
                w_ill_3 = 2
                w_died = 1

                vars = ctx.vars

                if vars:
                    assert 'character' in vars
                    c = vars['character']
                    if c.age < 10:
                        w_healthy = 1000
                    if c.age >= 12:
                        w_ill_1 = 10
                    if c.age >= 15:
                        w_ill_2 = 10
                        w_died = 6
                    if c.age >= 18:
                        w_ill_3 = 8
                    if c.age >= 21:
                        w_died = 500

                return [
                    (T('null@1y'), w_null),
                    (T('healthy@1y', target="Healthy"), w_healthy),
                    (T('ill_1@1y', target="MinorIll"), w_ill_1),
                    (T('ill_2@1y', target="SeriousIll"), w_ill_2),
                    (T('ill_3@1y', target="TerminalIll"), w_ill_3),
                    (T('accident@1y', target="Died"), w_died),
                ]

        with S('MinorIll') as s:
            @S.set_method(s)
            def transition_probability(ctx):
                w_null = 8
                w_healthy = 200
                w_ill_0 = 4
                w_ill_2 = 3
                w_ill_3 = 2
                w_died = 1
                vars = ctx.vars

                if vars:
                    assert 'character' in vars
                    c = vars['character']
                    if c.age < 10:
                        w_healthy = 1000
                    if c.age >= 12:
                        w_ill_0 = 10
                    if c.age >= 15:
                        w_ill_2 = 10
                        w_died = 6
                    if c.age >= 18:
                        w_ill_3 = 12
                    if c.age >= 21:
                        w_died = 500

                return [
                    (T('null@1y'), w_null),
                    (T('healthy@1y', target="Healthy"), w_healthy),
                    (T('ill_0@1y', target="WithIll"), w_ill_0),
                    (T('ill_2@1y', target="SeriousIll"), w_ill_2),
                    (T('ill_3@1y', target="TerminalIll"), w_ill_3),
                    (T('accident@1y', target="Died"), w_died),
                ]


        with S('SeriousIll') as s:
            @S.set_method(s)
            def transition_probability(ctx):
                w_null = 8
                w_healthy = 100
                w_ill_0 = 4
                w_ill_1 = 3
                w_ill_3 = 2
                w_died = 1
                vars = ctx.vars

                if vars:
                    assert 'character' in vars
                    c = vars['character']
                    if c.age < 10:
                        w_healthy = 1000
                    if c.age >= 12:
                        w_ill_0 = 10
                    if c.age >= 15:
                        w_ill_1 = 10
                        w_died = 10
                    if c.age >= 18:
                        w_ill_3 = 8
                    if c.age >= 21:
                        w_died = 500

                return [
                    (T('null@1y'), w_null),
                    (T('healthy@1y', target="Healthy"), w_healthy),
                    (T('ill_0@1y', target="WithIll"), w_ill_0),
                    (T('ill_1@1y', target="MinorIll"), w_ill_1),
                    (T('ill_3@1y', target="TerminalIll"), w_ill_3),
                    (T('die_from_illness@1y', target="Died"), w_died),
                ]

        with S('TerminalIll') as s:
            @S.set_method(s)
            def transition_probability(ctx):
                w_null = 16
                w_healthy = 0
                w_ill_0 = 0
                w_ill_1 = 0
                w_ill_2 = 0
                w_died = 8

                vars = ctx.vars

                if vars:
                    assert 'character' in vars
                    c = vars['character']
                    if c.age <= 15:
                        w_null = 12
                    if c.age >= 19:
                        w_null = 8

                return [
                    (T('null@1y'), w_null),
                    (T('healthy@1y', target="Healthy"), w_healthy),
                    (T('ill_0@1y', target="WithIll"), w_ill_0),
                    (T('ill_1@1y', target="MinorIll"), w_ill_1),
                    (T('ill_3@1y', target="SeriousIll"), w_ill_2),
                    (T('die_from_illness@1y', target="Died"), w_died),
                ]
            
        with S('Died') as s:
            s.on_entry = lambda ctx: print(f"{ctx.vars['character'].name} Died")
            s.final = True

    return schema


def test_edu_and_work():
    schema = make_edu_and_work_schema()
    ctx = RuntimeContext(schema)

    has_work = schema.get_target('EduAndWork/Work/Promotion')

    for year in range(1, 40):
        current_state, prev_state, event_list = ctx.tick_1y()

        if current_state is None:
            break

        print(f"Year {year} | {prev_state} -> {current_state} | {event_list}")

        time.sleep(0.5)

def test_life_status():
    schema = make_life_schema()

    class Character:
        def __init__(self, name) -> None:
            self.age = 0
            self.name = name

    ctx = RuntimeContext(schema)
    character = Character('Jack')
    ctx.vars['character'] = character

    for year in range(1, 70):
        character.age += 1
        current_state, prev_state, event_list = ctx.tick_1y()

        if current_state is None:
            break

        print(f"Year {year} | {prev_state} -> {current_state} | {event_list}")

        time.sleep(0.1)


if __name__ == "__main__":
    # test_edu_and_work()
    test_life_status()






