// Read a Declarative Jenkinsfile with Groovy's own parser and print it in the JSON form that
// Jenkins' pipeline-model-definition plugin describes in ast-schema.json. Any mistake in the
// Groovy stops here with a line number. The schema then judges which block may stand where.
//
//     groovy jenkinsfile_to_json.groovy Jenkinsfile > pipeline.json
import groovy.json.JsonOutput
import org.codehaus.groovy.ast.builder.AstBuilder
import org.codehaus.groovy.ast.expr.*
import org.codehaus.groovy.control.CompilePhase

def source = new File(args[0]).text
def top = new AstBuilder().buildFromString(CompilePhase.CONVERSION, false, source)[0].statements

def text = { from ->                                    // the source of an expression
    def lines = source.readLines()[(from.lineNumber - 1)..(from.lastLineNumber - 1)]
    lines[-1] = lines[-1].take(from.lastColumnNumber - 1)
    lines[0] = lines[0].drop(from.columnNumber - 1)
    lines.join('\n')
}
def value = { e -> e instanceof ConstantExpression ? [isLiteral: true, value: e.value]
                                                   : [isLiteral: false, value: text(e)] }
def parts = { call -> call.arguments instanceof TupleExpression ? call.arguments.expressions : [] }
def block = { call -> parts(call).find { it instanceof ClosureExpression }?.code?.statements*.expression }
def named = { call -> parts(call).findAll { it instanceof MapExpression }*.mapEntryExpressions.flatten() }
def plain = { call -> parts(call).findAll { !(it instanceof MapExpression || it instanceof ClosureExpression) } }
def arguments = { call -> named(call) ?
    named(call).collect { [key: it.keyExpression.value, value: value(it.valueExpression)] } :
    plain(call).collect(value) }
def call = { c -> [name: c.methodAsString, arguments: arguments(c)] }
def step
step = { c -> block(c) ? call(c) + [children: block(c).collect(step)] : call(c) }
def agent = { c ->
    def inner = block(c)
    inner ? [type: inner[0].methodAsString, argument: value(plain(inner[0])[0])] : [type: parts(c)[0].name]
}
def fields = { c -> block(c).collectEntries { [it.methodAsString, value(plain(it)[0])] } }
def variable = { e ->                                   // NAME = 'text' or NAME = credentials('id')
    def right = e.rightExpression
    def given = right instanceof MethodCallExpression ?
        [name: right.methodAsString, arguments: plain(right).collect(value)] : value(right)
    [key: e.leftExpression.text, value: given]
}

def section
section = { c ->
    def name = c.methodAsString
    switch (name) {
        case 'agent': return [agent: agent(c)]
        case ['options', 'parameters']: return [(name): [(name): block(c).collect(call)]]
        case 'input': return [input: fields(c)]
        case 'environment': return [environment: block(c).collect(variable)]
        case 'steps': return [branches: [[name: 'default', steps: block(c).collect(step)]]]
        case 'stages': return [stages: block(c).collect { stage ->
            block(stage).collectEntries(section) + [name: plain(stage)[0].value] }]
        default: return [(name): text(c)]               // unknown: let the schema refuse it
    }
}
def pipeline = top[0].expression
assert top.size() == 1 && pipeline.methodAsString == 'pipeline'
println JsonOutput.prettyPrint(JsonOutput.toJson([pipeline: block(pipeline).collectEntries(section)]))
